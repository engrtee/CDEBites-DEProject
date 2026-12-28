# CDEBite Unified Data Platform

An end-to-end, production-style data platform for **CDEBite**, an on-demand food delivery
company operating in Lisbon, Porto, Braga and Coimbra. It brings three disconnected sources
into one tested, modelled warehouse so the business can answer questions about
**order profitability, delivery delays, promo and funnel performance, and data reliability**.

| | |
|---|---|
| **Sources** | Supabase Postgres (6 tables), AWS S3 Parquet events and GPS telemetry, 4 Google Sheets |
| **Raw layer** | Amazon S3, Parquet, with load metadata |
| **Warehouse** | Amazon Redshift Serverless |
| **Transformation** | dbt (staging → marts, 48 tests) |
| **Orchestration** | Apache Airflow 3 |
| **Infrastructure** | Terraform, with remote state in S3 |
| **Packaging / CI/CD** | Docker image on Docker Hub, GitHub Actions |

---

## 1. Business problem

CDEBite's data lives in tools that evolved separately, so leadership can't answer:

1. **Order profitability.** Payment retries, discounts, commission rates, courier pay and refunds sit in different systems.
2. **Delivery delays.** Is a late order caused by the restaurant, the courier, or peak-hour congestion?
3. **Marketing and funnel.** Which promo codes bring repeat customers, and where do users drop off before checkout?
4. **Data reliability.** Messy spreadsheets, duplicate GPS pings and payment retries, and late-arriving files.

## 2. Architecture

```mermaid
flowchart LR
    subgraph CDE["CDE AWS account (source, read only)"]
        SB[(Supabase Postgres<br/>6 tables)]
        SSM[SSM Parameter Store<br/>Supabase credentials]
        S3SRC[(S3 source bucket<br/>app_events, driver_gps_pings)]
    end

    subgraph OWN["Own AWS account (target, Terraform-managed)"]
        RAW[(S3 raw bucket<br/>Parquet + _state/)]
        RS[(Redshift Serverless<br/>raw_data → staging → marts)]
        SM[Secrets Manager<br/>Redshift password]
        TFS[(S3 Terraform state)]
    end

    subgraph RUN["Airflow 3 in Docker"]
        E1[extract_supabase]
        E2[extract_s3]
        L[load_redshift<br/>COPY]
        D[dbt_build<br/>models + tests]
    end

    SSM -. credentials .-> E1
    SB --> E1 --> RAW
    S3SRC --> E2 --> RAW
    RAW --> L --> RS
    SM -. password .-> L
    SM -. password .-> D
    RS --> D --> RS
    RS --> BI[Analytics / ML]

    GH[GitHub Actions<br/>CI: lint · CD: build + push] --> DH[(Docker Hub<br/>tilesanmi/cdebite-pipeline)]
    TF[Terraform] --> OWN
```

**Flow:** Airflow runs the two extractors in parallel. They write Parquet to the raw bucket. The loader then COPYs the raw files into Redshift, and dbt builds the clean and modelled layers and runs every test.

### Two AWS accounts (a key design decision)
The CDE-provided user has **S3 and SSM permissions only**, and can't create IAM, Redshift or networking resources. The brief requires those to be Terraformed, so **all target infrastructure lives in my own AWS account**. The pipeline uses **two boto3 sessions**: the CDE profile to read the source, and a least-privilege pipeline user to write the target. A direct S3-to-S3 copy would need one identity with access to both buckets, so each file is streamed through memory instead.

## 3. Project structure

```
CDEBites-DEProject/
├── terraform/                 # Infrastructure as code
│   ├── bootstrap/             # Creates the S3 bucket for remote state (local state, run once)
│   ├── versions.tf            # Terraform + provider versions, S3 backend (use_lockfile)
│   ├── providers.tf           # AWS provider: profile, region, default tags
│   ├── s3.tf                  # Raw data lake bucket (versioned, encrypted, private)
│   ├── iam.tf                 # Pipeline IAM user + Redshift IAM role (least privilege)
│   ├── network.tf             # Default VPC lookup + Redshift security group
│   ├── redshift.tf            # Redshift Serverless namespace + workgroup
│   └── outputs.tf             # Values the code needs (bucket, host, secret ARN)
├── src/cdebite/               # Pipeline code (installable package)
│   ├── config/settings.py     # Only place that reads environment variables
│   ├── utils/                 # Logging, AWS sessions, raw-layer helpers
│   ├── extract/               # supabase_extractor.py, s3_extractor.py
│   ├── load/                  # redshift_loader.py (COPY into raw_data)
│   └── transform/             # run_dbt.py (fetches the Redshift secret, runs dbt)
├── dbt/                       # dbt project: staging + marts + tests
├── dags/cdebite_pipeline.py   # Airflow DAG (thin: calls the package)
├── docker/Dockerfile          # Airflow + pipeline + dbt in one image
├── docker-compose.yml         # Local Airflow (Postgres + Airflow standalone)
├── .github/workflows/         # ci.yml (lint/validate) + cd.yml (build + push)
├── docs/                      # Data profile, IAM matrix, diagrams
├── DECISIONS.md               # Every design decision and why
├── .env.example               # All settings (names only, no values)
└── pyproject.toml / requirements.txt
```

## 4. Tools and why

| Layer | Tool | Why this choice |
|---|---|---|
| Infrastructure | **Terraform** | Reproducible, reviewable and destroyable infrastructure. Remote state in S3 with native locking (`use_lockfile`; DynamoDB locking is deprecated). |
| Raw storage | **S3 + Parquet** | Cheap, durable and columnar. Required by the brief. |
| Warehouse | **Redshift Serverless** | Pay only while queries run, smallest size 8 RPU, native S3 `COPY` |
| Extraction | **Python** (boto3, SQLAlchemy, pandas, pyarrow) | Full control over incremental logic, idempotency and two-account access |
| Secrets | **SSM Parameter Store** (source), **Secrets Manager** (Redshift) | No credentials in code, images or git |
| Transformation | **dbt** | SQL models with dependencies, documentation and built-in tests |
| Orchestration | **Airflow 3** | Scheduling, dependencies, retries and failure alerts |
| Packaging | **Docker + Docker Hub** | The same environment everywhere |
| CI/CD | **GitHub Actions** | Lint and validate on every push; build and push the image on `main` |

## 5. Data pipeline in detail

### Extraction (raw layer)
| Source | Method | Incremental strategy |
|---|---|---|
| Supabase: users, restaurants, orders, payments | SQL via SQLAlchemy; credentials from **one SSM parameter** (JSON) at runtime | **Watermark on `updated_at`**, stored in `_state/` in the raw bucket and saved **only after** a successful write |
| Supabase: order_items, couriers | Same | **Full load** (no `updated_at` in the source) |
| S3: app_events, driver_gps_pings | `list_objects_v2` + `get_object` with the CDE session, written with the pipeline session | **Manifest of key + ETag**: only new or changed files are copied, so **late-arriving partitions** are picked up |

Raw-layer rules: Parquet written straight from memory to S3, **snake_case column names**, a fixed column order per entity (Redshift COPY from Parquet maps columns by position), **every value stored as text** (types are cast and tested in dbt), and metadata columns `_source_system`, `_source_object`, `_extracted_at` and `_batch_id`.

### Load
`TRUNCATE` + `COPY ... FORMAT AS PARQUET IAM_ROLE ...` into `raw_data.*`. Redshift reads S3 itself through a Terraform-managed IAM role, so no keys are involved. The schema is called `raw_data` because `RAW` is a Redshift reserved word.

| Table | Rows |
|---|---|
| users | 2,000 |
| restaurants | 120 |
| orders | 15,500 |
| order_items | 38,754 |
| payments | 17,327 (about 1,800 more than orders: **payment retries**) |
| couriers | 150 |
| app_events | 77,490 |
| driver_gps_pings | 80,073 |

### Transformation (dbt)
| Layer | Models | Purpose |
|---|---|---|
| **staging** (views) | 8 `stg_*` models | Safe type casts (bad values become NULL, not a crash), cleaned emails, phones, cities and statuses, **deduplication** (latest version per key) |
| **marts** (tables) | `fct_orders`, `dim_users`, `dim_restaurants`, `dim_couriers` | Star schema. `fct_orders` (**one row per order**) has the amount actually paid (failed retries excluded), a retry flag, items, the **delivery time split into stages**, a late flag and the peak hour. |
| | `mart_delivery_performance` | Delay breakdown by city × cuisine × hour |
| | `mart_promo_performance` | Promo codes: repeat vs one-time customers |
| | `mart_funnel_daily` | Funnel step counts per day, plus ingestion delay |

**Tests: 48 passing.** Unique and not-null on every key, relationships between facts and dimensions, email validity, and a **reconciliation test** (subtotal − discount + delivery fee = total).

### Orchestration (Airflow)
`[extract_supabase, extract_s3] >> load_redshift >> dbt_build`

| Brief requirement | How it's met |
|---|---|
| Idempotency | Watermarks and manifests are saved after writes, file names are deterministic (overwrite, never duplicate), the load is TRUNCATE + COPY, dbt rebuilds, and `max_active_runs=1` |
| Incremental processing | Watermark (Supabase) and ETag manifest (S3) |
| Retries | `retries=2`, a 5-minute delay, exponential backoff |
| Failure alerts | `on_failure_callback` logs the failure and posts to Slack when `SLACK_WEBHOOK_URL` is set |
| Testing | `dbt build` runs every test, and a failing test fails the task |

## 6. Security
- **No secrets in git, code or images.** `.env`, `tfvars`, state files and `backend.hcl` are gitignored, and `.dockerignore` excludes `.env`.
- Supabase credentials are read from **SSM** at runtime. The Redshift password is **generated by Redshift and stored in Secrets Manager**.
- **Least privilege.** The pipeline user can only read and write the raw bucket and read the Redshift secret, and the Redshift role can only read the raw bucket.
- AWS credentials come from **named profiles**, mounted read-only into the container.
- Redshift is reachable only from one IP (security group, port 5439), over SSL.

## 7. How to set it up

**Prerequisites:** Python 3.10+, Terraform 1.11+, the AWS CLI, Docker Desktop, an AWS account, and the CDE credentials.

```bash
# 1. AWS profiles
aws configure --profile cdebite-target       # your admin user (for Terraform)
aws configure --profile CoreDataEngineers    # CDE-provided user (source)

# 2. Infrastructure
cd terraform/bootstrap && cp terraform.tfvars.example terraform.tfvars
terraform init && terraform apply              # creates the state bucket
cd .. && cp backend.hcl.example backend.hcl    # set the bucket name
cp terraform.tfvars.example terraform.tfvars   # set my_ip_cidr = "<your-ip>/32"
terraform init -backend-config=backend.hcl && terraform apply
terraform output                               # copy the values into .env

# 3. Pipeline user key (console: IAM -> cdebite-pipeline -> Create access key)
aws configure --profile cdebite-pipeline

# 4. Python
cd .. && python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt && pip install -e .
cp .env.example .env                           # fill in the values

# 5. Run each step by hand
python -m cdebite.extract.supabase_extractor
python -m cdebite.extract.s3_extractor
python -m cdebite.load.redshift_loader
python -m cdebite.transform.run_dbt build

# 6. Or run everything with Airflow
docker compose up -d                           # http://localhost:8080 -> trigger cdebite_pipeline
```

**CI/CD setup:** in GitHub → Settings → Secrets and variables → Actions, add the variable `DOCKERHUB_USERNAME` and the secret `DOCKERHUB_TOKEN` (a Docker Hub access token).

**Teardown (cost control):** `cd terraform && terraform destroy`.

## 8. Known limitations and next steps
- **Google Sheets** (commission rates, courier shifts and bonuses, promos, refunds) aren't ingested yet. The next step is a service-account extractor. This is also what's needed to complete **net contribution margin** per order: `fct_orders` already holds every revenue component.
- **"Late" means more than 45 minutes,** which is an assumption to agree with the business.
- **Redshift is public, locked to one IP.** My mobile ISP changes the IP, which means updating `my_ip_cidr`. Production fix: a private endpoint behind a bastion host or VPN.
- **Airflow runs in `standalone` mode** (development only). Production would run the scheduler, API server and workers separately, or use a managed service.
- **The pipeline user has long-lived access keys** because it runs on a laptop and in Docker. Production fix: an IAM role on AWS compute, IAM Identity Center for engineers, and OIDC for CI.
- **The raw tables are fully reloaded** (TRUNCATE + COPY), which is fine at this size. At scale, COPY only new prefixes or use Spectrum.

## 9. Decisions log
See [`DECISIONS.md`](DECISIONS.md) for every design choice and the reason behind it.

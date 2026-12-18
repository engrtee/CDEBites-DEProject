# Data Profile

## Supabase
### users -
- This table contains all the users 
- updated_at: yes/no
- PK unique: yes/no
- Mess: ...

### couriers
- This table contains all the couriers present in the database.
- updated_at: The table does not have updated at column, but it has the created at column. Its a dimensions table. Its has 150 records.
- PK unique: It has primary keys which is the courier id . 
- Mess: ... The table looks okay but upon close view, the phone numbers are not uniform in alignment. some of them look like numbers and some like actual phone numbers. 

### payments
- updated_at: yes/no
- PK unique: yes/no
- Mess: ...

### order_items
This table contains all the order items. more like the actal items people order for. This has about 38,754 records. Its a dimensions table
- updated_at: it has no updated at column apparently because its a dimensions table
- PK unique: yes it does have a unique primary key which is the order item id . its a uuid data type. 
- Mess: ...so far so good it looks clean 

### orders -
This table contains all the orders 
- updated_at: yes/no- It has updated at because its a fact table
- PK unique: yes/no - it has a primary key - 
- Mess: ... I cant notice any at the moment. 

### restaurants
- updated_at: yes/no - It does not have restaurant name
- PK unique: yes/no - This is a yes it has a restaurant id
- Mess: ...




(repeat for , , , , )

## S3
### app_events
- Partitions: year/month/day - The partitions are by year and by month and day. although what we have currently is just for the month of october
- Late files: yes/no, how late- I have not confirmed this. 
- Mess: ...
### driver_gps_pings
- 

## Google Sheets
### Courier_shifts_incentives
- What it holds: ... It holds the incentives 
- Key column(s): ...
- Mess: ...

### Marketing_campaigns_promos
- What it holds: ...
- Key column(s): ...
- Mess: ...

### Support_refunds_disputes
- What it holds: ...
- Key column(s): ...
- Mess: ...

### Restuarant_commission_contracts
- What it holds: ...
- Key column(s): ...
- Mess: ...

### restuarant_commission_contracts
- What it holds: ...
- Key column(s): ...
- Mess: ...




## Decisions this drives
- Incremental tables: ... The incremental tables will likely be for the orders, d
- Full-load tables: ...
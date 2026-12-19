import os
import dotenv

from dotenv import load_dotenv
from pathlib import Path

#load environment variables from .env file
load_dotenv()

dotenv_path = Path('.') / '.env'
load_dotenv(dotenv_path)

# Access environment variables
SOURCE_AWS_PROFILE = os.getenv("SOURCE_AWS_PROFILE")
SOURCE_AWS_REGION = os.getenv("SOURCE_AWS_REGION")
SOURCE_BUCKET_NAME  = os.getenv("SOURCE_BUCKET_NAME")


# SSM Parameter names
SSM_SUPABASE_HOST_PARAM = os.getenv("SSM_SUPABASE_HOST_PARAM")
SSM_SUPABASE_USER_PARAM = os.getenv("SSM_SUPABASE_USER_PARAM")
SSM_SUPABASE_PASSWORD_PARAM = os.getenv("SSM_SUPABASE_PASSWORD_PARAM")
SSM_SUPABASE_DB_PARAM = os.getenv("SSM_SUPABASE_DB_PARAM")


# Target account (Tosin Ilesanmi)
TARGET_AWS_PROFILE = os.getenv("TARGET_AWS_PROFILE")
TARGET_AWS_REGION = os.getenv("TARGET_AWS_REGION")
TARGET_BUCKET_NAME  = os.getenv("TARGET_BUCKET_NAME")

print(f"source aws profile: {SOURCE_AWS_PROFILE}")  

print(f"SOURCE_AWS_REGION {SOURCE_AWS_REGION}")  

print(f"SOURCE_BUCKET_NAME: {SOURCE_BUCKET_NAME}")  




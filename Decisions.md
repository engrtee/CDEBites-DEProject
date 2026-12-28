# I created the .env file and added the variables
# I also configured the aws profile with aws cli using access keys. Later I am going to use identity federation for this though. 
# Thank you Jesus. 

# I created a config.py file to import all the required variables. The basic environment has been fully setup

# The next step is to define the IAM roles and build the remote state backend. 

# Possible IAM Roles. 
# i.    IAM Role for pulling data from Supabase
# ii.   IAM Role for pulling data from AWS S3 Bucket. 
# iii.  IAM Role for creating the S3 Bucket 
# iv.   IAM Role for creating the Redshift 
# v.    IAM Role for copying the data from S3 to Redshift
# vi.   IAM Role for Airflow 
# vii.  IAM Role for 
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
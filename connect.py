import os
import snowflake.connector
from dotenv import load_dotenv

load_dotenv()


conn = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER").upper(),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse='snowflake_learning_wh',
    database='RETAIL_DW',
    schema='RETAIL_SCHEMA',
    role='SYSADMIN',
)

cur = conn.cursor()
cur.execute("SELECT * FROM DIM_CUSTOMER WHERE customer_id IN ('CUST01','CUST02')")
for row in cur:
    print(row)

cur.close()
conn.close()
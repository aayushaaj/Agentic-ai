import os, re
import snowflake.connector

def connect():
    return snowflake.connector.connect(
        server_session_keep_alive=True,
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        role=os.environ["SNOWFLAKE_ROLE"],
    )


def run_select(sql: str, limit: int = 200) -> list[dict]:
    
    sql = sql.strip().rstrip(";")
    starts_with_select = re.match(
        r"(?is)^\s*(select|with)\b", sql
    )
    
    has_multiple_statements = ";" in sql
  
    if not starts_with_select or has_multiple_statements:
        raise ValueError("Only one read-only SELECT is allowed.")
    with connect() as conn:
    
        cursor = conn.cursor(snowflake.connector.DictCursor)

        cursor.execute(sql)
        return cursor.fetchmany(limit)

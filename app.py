# import os
# import streamlit as st
# import pandas as pd
# from sqlalchemy import create_engine, inspect, text
# import openai
# from dotenv import load_dotenv
# load_dotenv(override=True)


# DB_URI = os.getenv("DATABASE_URL")
# OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# print("Using OPENAI_API_KEY:", os.getenv("OPENAI_API_KEY"))
# # Initialize OpenAI client once
# client = openai.OpenAI(api_key=OPENAI_API_KEY)

# engine = create_engine(DB_URI)
# SCHEMAS = ['career', 'master']

# # ====== LOAD DATABASE SCHEMA ======

# @st.cache_data(show_spinner=False)
# def load_schema():
#     inspector = inspect(engine)
#     schema_dict = {}
#     for schema in SCHEMAS:
#         schema_dict[schema] = {}
#         try:
#             for table in inspector.get_table_names(schema=schema):
#                 cols = inspector.get_columns(table, schema=schema)
#                 schema_dict[schema][table] = [
#                     f"{col['name']} ({str(col['type'])})" for col in cols
#                 ]
#         except Exception as ex:
#             st.error(f"Error loading schema '{schema}': {ex}")
#     return schema_dict

# schema_info = load_schema()

# def schema_markdown(schema_dict):
#     s_md = ""
#     for schema, tables in schema_dict.items():
#         s_md += f"**{schema.upper()} schema:**\n"
#         for table, columns in tables.items():
#             s_md += f"- `{table}`: " + ', '.join(columns) + "\n"
#     return s_md

# # ====== OUR ENHANCED SYSTEM PROMPT FOR THE LLM ======

# def build_system_prompt(schema_dict):
#     schema_md = schema_markdown(schema_dict)
#     prompt = f"""
# You are a senior data analyst helping business users get instant analytics from a database.

# ## Schema Reference
# {schema_md}

# ## Mapping of Common User Phrases to Database Fields
# - "job profile", "job profiles", "job title", "profile" -> job_role
# - "industry domain", "industry domains", "sector" -> sector_industry_domain
# - "function domain", "functional domain", "functional area" -> functional_domain
# - "open roles", "active jobs" -> jobs posted in past 15 days
# - "vacancy", "vacancies" -> job_vacancies

# - Whenever a user asks for "top N" or "trending N", "most popular", etc., use SQL LIMIT N (let N be what user specifies or 10 by default).
# - If the user says "recent", "current", "last X days/weeks", apply date filters using the most relevant date column.

# --------------------------
# ## Query Examples

# User: "Name trending 10 job roles"
# SQL:
# SELECT job_role, COUNT(*) AS job_count
# FROM career.job_list_txn
# GROUP BY job_role
# ORDER BY job_count DESC
# LIMIT 10;

# User: "What are the top 5 job profiles?"
# SQL:
# SELECT job_role, COUNT(*) AS job_count
# FROM career.job_list_txn
# GROUP BY job_role
# ORDER BY job_count DESC
# LIMIT 5;

# User: "Total count and names of all function domains"
# SQL:
# SELECT COUNT(DISTINCT functional_domain) AS total_functional_domains
# FROM master.job_roles_mapped;
# SELECT DISTINCT functional_domain FROM master.job_roles_mapped;

# User: "How many sector/industry domains are there?"
# SQL:
# SELECT COUNT(DISTINCT sector_industry_domain) AS total_sector_industry_domains
# FROM master.job_roles_mapped;
# SELECT DISTINCT sector_industry_domain FROM master.job_roles_mapped;

# User: "Job roles mapped to Marketing function domain"
# SQL:
# SELECT COUNT(DISTINCT job_role) AS total_job_roles
# FROM master.job_roles_mapped
# WHERE functional_domain = 'Marketing';

# User: "Functional domains under a given sector"
# SQL:
# SELECT COUNT(DISTINCT functional_domain) AS total_functional_domains
# FROM master.job_roles_mapped
# WHERE sector_industry_domain = '<Sector Industry Domain Name>';

# User: "Number of active jobs in last 15 days"
# SQL:
# SELECT COUNT(*) AS active_jobs
# FROM career.job_list_txn
# WHERE job_posted_date_time >= CURRENT_DATE - INTERVAL '15 days';

# User: "Vacancies per country"
# SQL:
# SELECT country, COUNT(*) AS job_count, SUM(CAST(job_vacancies AS INTEGER)) AS total_vacancies
# FROM career.job_list_txn
# GROUP BY country
# ORDER BY total_vacancies DESC;

# --------------------------
# 1. Use the user query intent to choose the most relevant columns.
# 2. Always try to interpret synonyms or fuzzy field names using table/column info.
# 3. Never output explanation, just **return only valid SQL**.
# 4. If intent matches multiple queries, return all needed SQL statements each on new lines.
# """
#     return prompt

# # ====== PROMPT LLM TO GENERATE SQL ======

# def generate_sql(user_input, schema_dict):
#     sys_prompt = build_system_prompt(schema_dict)
#     response = client.chat.completions.create(
#         model="gpt-4o",
#         messages=[
#             {"role": "system", "content": sys_prompt},
#             {"role": "user", "content": user_input}
#         ],
#         temperature=0
#     )
#     sql = response.choices[0].message.content.strip()
#     return sql

# # ====== RUN SQL ON THE DATABASE ======

# def execute_sql(query):
#     try:
#         with engine.connect() as conn:
#             # If multiple queries, run all (semi-colon separated)
#             subqueries = [q.strip() for q in query.split(';') if q.strip()]
#             results = []
#             for q in subqueries:
#                 result = conn.execute(text(q))
#                 columns, rows = result.keys(), result.fetchall()
#                 df = pd.DataFrame(rows, columns=columns)
#                 results.append(df)
#             return {"status": "success", "data": results}
#     except Exception as ex:
#         return {"status": "error", "message": str(ex)}

# # ====== STREAMLIT UI ======

# st.set_page_config(page_title="SQL Analytics Agent", layout="wide")
# st.title("🤖 Analytics Agent: SQL from Natural Language")
# st.markdown(
#     "Describe your analytics question in plain English. "
#     "No need to know database column names—the AI will figure it out based on your intent!"
# )

# # Show schema/table info for user reference
# with st.expander("ℹ️ Database Schemas (Tables & Columns)"):
#     st.markdown(schema_markdown(schema_info))

# st.markdown("**Examples to try:**")
# st.markdown("""
# - Name trending 10 job roles
# - List the top 5 job profiles
# - Total count and names of all function domains
# - Job roles mapped to Marketing function domain
# - Functional domains under a given sector
# - Number of active jobs in last 15 days
# - Vacancies per country with totals
# """)

# user_input = st.text_area(
#     "Ask your analytics question here… (natural English or analytics lingo)",
#     height=75,
#     placeholder="E.g. Jobs posted last 2 weeks; Top industry domains; Job roles by sector"
# )

# if 'history' not in st.session_state:
#     st.session_state.history = []

# if st.button("Generate & Run SQL"):
#     if not user_input.strip():
#         st.warning("Please enter a question or analytics request.")
#     else:
#         with st.spinner("Generating SQL with GPT-4..."):
#             try:
#                 sql = generate_sql(user_input, schema_info)
#                 st.code(sql, language="sql")
#                 st.session_state.history.append(user_input)
#             except Exception as ex:
#                 st.error(f"🛑 Error: {ex}")
#                 sql = None

#         if sql:
#             st.write("🔄 Executing on database...")
#             result = execute_sql(sql)
#             if result["status"] == "success":
#                 dfs = result["data"]
#                 if all(df.empty for df in dfs):
#                     st.info("✅ Query ran, but returned no results.")
#                 else:
#                     for idx, df in enumerate(dfs):
#                         if len(dfs) > 1:
#                             st.markdown(f"**Result {idx+1}:**")
#                         st.dataframe(df, use_container_width=True)
#                         st.download_button(
#                             "Download as CSV", df.to_csv(index=False), f"result_{idx+1}.csv"
#                         )
#                         # Chart for numeric cols (if any)
#                         # num_cols = df.select_dtypes('number').columns
#                         # if len(num_cols) >= 1:
#                         #     st.subheader("📊 Quick Chart (first numeric column)")
#                         #     chart_col = num_cols[0]
#                         #     st.bar_chart(df.set_index(df.columns[0])[chart_col])
#             else:
#                 st.error(f"🛑 SQL Error:\n{result['message']}")

# if st.session_state.history:
#     with st.expander("🕑 Query history"):
#         for q in reversed(st.session_state.history):
#             st.write(f"- {q}")

# st.caption("Powered by OpenAI GPT-4 & Streamlit | Connects securely to your database | Prompt tuned for business analytics.")





#######open ai 



import os
import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, inspect, text
import openai
from dotenv import load_dotenv
load_dotenv(override=True)

DB_URI = os.getenv("DATABASE_URL")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = openai.OpenAI(api_key=OPENAI_API_KEY)
engine = create_engine(DB_URI)
SCHEMAS = ['career', 'master']

@st.cache_data(show_spinner=False)
def load_schema():
    inspector = inspect(engine)
    schema_dict = {}
    for schema in SCHEMAS:
        schema_dict[schema] = {}
        try:
            for table in inspector.get_table_names(schema=schema):
                cols = inspector.get_columns(table, schema=schema)
                schema_dict[schema][table] = [
                    f"{col['name']} ({str(col['type'])})" for col in cols
                ]
        except Exception as ex:
            st.error(f"Error loading schema '{schema}': {ex}")
    return schema_dict

schema_info = load_schema()

def schema_markdown(schema_dict):
    s_md = ""
    for schema, tables in schema_dict.items():
        s_md += f"**{schema.upper()} schema:**\n"
        for table, columns in tables.items():
            s_md += f"- `{table}`: " + ', '.join(columns) + "\n"
    return s_md

def build_system_prompt(schema_dict):
    schema_md = schema_markdown(schema_dict)
    prompt = f"""
You are a senior data analyst helping business users get instant analytics from a database.

## Schema Reference
{schema_md}

## Mapping of Common User Phrases to Database Fields
- "job profile", "job profiles", "job title", "profile" -> job_role
- "industry domain", "industry domains", "sector" -> sector_industry_domain
- "function domain", "functional domain", "functional area" -> functional_domain
- "open roles", "active jobs" -> jobs posted in past 15 days
- "vacancy", "vacancies" -> job_vacancies

- Whenever a user asks for "top N" or "trending N", "most popular", etc., use SQL LIMIT N (let N be what user specifies or 10 by default).
- If the user says "recent", "current", "last X days/weeks", apply date filters using the most relevant date column.

--------------------------
## Query Examples

User: "Name trending 10 job roles"
SQL:
SELECT job_role, COUNT(*) AS job_count
FROM career.job_list_txn
GROUP BY job_role
ORDER BY job_count DESC
LIMIT 10;

User: "What are the top 5 job profiles?"
SQL:
SELECT job_role, COUNT(*) AS job_count
FROM career.job_list_txn
GROUP BY job_role
ORDER BY job_count DESC
LIMIT 5;

User: "Total count and names of all function domains"
SQL:
SELECT COUNT(DISTINCT functional_domain) AS total_functional_domains
FROM master.job_roles_mapped;
SELECT DISTINCT functional_domain FROM master.job_roles_mapped;

User: "How many sector/industry domains are there?"
SQL:
SELECT COUNT(DISTINCT sector_industry_domain) AS total_sector_industry_domains
FROM master.job_roles_mapped;
SELECT DISTINCT sector_industry_domain FROM master.job_roles_mapped;

User: "Job roles mapped to Marketing function domain"
SQL:
SELECT COUNT(DISTINCT job_role) AS total_job_roles
FROM master.job_roles_mapped
WHERE functional_domain = 'Marketing';

User: "Functional domains under a given sector"
SQL:
SELECT COUNT(DISTINCT functional_domain) AS total_functional_domains
FROM master.job_roles_mapped
WHERE sector_industry_domain = '<Sector Industry Domain Name>';

User: "Number of active jobs in last 15 days"
SQL:
SELECT COUNT(*) AS active_jobs
FROM career.job_list_txn
WHERE job_posted_date_time >= CURRENT_DATE - INTERVAL '15 days';

User: "Vacancies per country"
SQL:
SELECT country, COUNT(*) AS job_count, SUM(CAST(job_vacancies AS INTEGER)) AS total_vacancies
FROM career.job_list_txn
GROUP BY country
ORDER BY total_vacancies DESC;

--------------------------
1. Use the user query intent to choose the most relevant columns.
2. Always try to interpret synonyms or fuzzy field names using table/column info.
3. Never output explanation, just **return only valid SQL**.
4. If intent matches multiple queries, return all needed SQL statements each on new lines.
"""
    return prompt

def generate_sql(user_input, schema_dict):
    sys_prompt = build_system_prompt(schema_dict)
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_input}
        ],
        temperature=0
    )
    sql = response.choices[0].message.content.strip()
    return sql

def execute_sql(query):
    try:
        query = query.strip()
        if query.startswith("```sql") or query.startswith("```"):
            query = query.replace("```sql", "").replace("```", "").strip()
        with engine.connect() as conn:
            subqueries = [q.strip() for q in query.split(';') if q.strip()]
            results = []
            for q in subqueries:
                result = conn.execute(text(q))
                columns, rows = result.keys(), result.fetchall()
                df = pd.DataFrame(rows, columns=columns)
                results.append(df)
            return {"status": "success", "data": results}
    except Exception as ex:
        return {"status": "error", "message": str(ex)}

# ====== STREAMLIT UI ======

st.set_page_config(page_title="SQL Analytics Agent", layout="wide")
st.title("🤖 Analytics Agent: SQL from Natural Language")
st.markdown(
    "Describe your analytics question in plain English. "
    "No need to know database column names—the AI will figure it out based on your intent!"
)

with st.expander("ℹ️ Database Schemas (Tables & Columns)"):
    st.markdown(schema_markdown(schema_info))

st.markdown("**Examples to try:**")
st.markdown("""
- Name trending 10 job roles
- List the top 5 job profiles
- Total count and names of all function domains
- Job roles mapped to Marketing function domain
- Functional domains under a given sector
- Number of active jobs in last 15 days
- Vacancies per country with totals
""")

user_input = st.text_area(
    "Ask your analytics question here… (natural English or analytics lingo)",
    height=75,
    placeholder="E.g. Jobs posted last 2 weeks; Top industry domains; Job roles by sector"
)

if 'history' not in st.session_state:
    st.session_state.history = []

if st.button("Generate & Run SQL"):
    if not user_input.strip():
        st.warning("Please enter a question or analytics request.")
    else:
        with st.spinner("Generating SQL with GPT-4..."):
            try:
                sql = generate_sql(user_input, schema_info)
                st.code(sql, language="sql")
                st.session_state.history.append(user_input)
            except Exception as ex:
                st.error(f"🛑 Error: {ex}")
                sql = None

        if sql:
            st.write("🔄 Executing on database...")
            result = execute_sql(sql)
            if result["status"] == "success":
                dfs = result["data"]
                if all(df.empty for df in dfs):
                    st.info("✅ Query ran, but returned no results.")
                else:
                    for idx, df in enumerate(dfs):
                        if len(dfs) > 1:
                            st.markdown(f"**Result {idx+1}:**")
                        st.dataframe(df, use_container_width=True)
            else:
                st.error(f"🛑 SQL Error:\n{result['message']}")

if st.session_state.history:
    with st.expander("🕑 Query history"):
        for q in reversed(st.session_state.history):
            st.write(f"- {q}")

st.caption("Powered by OpenAI GPT-4 & Streamlit | Connects securely to your database | Prompt tuned for business analytics.")

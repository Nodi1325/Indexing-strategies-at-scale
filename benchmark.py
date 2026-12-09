import os
import time
import psycopg2
from psycopg2.extras import execute_values
import pandas as pd

DB_CONFIG = {
    "host": "localhost",
    "port": 1325,
    "database": "university_db",
    "user": "postgres",
    "password": "1234"
}

TEST_STUDENTS = [1050, 24500, 51200, 78900, 95400]
TEST_SEMESTERS = [2, 6, 10, 14, 18]
WRITE_BATCH_SIZE = 2000

INDEX_CONFIGS = [
    {
        "name": "1_No_Index",
        "3nf": [],
        "flat": []
    },
    {
        "name": "2_Single_BTree",
        "3nf": [
            "CREATE INDEX idx_3nf_btree_stu ON results_3nf (student_id);",
            "CREATE INDEX idx_3nf_btree_sem ON results_3nf (semester_id);"
        ],
        "flat": [
            "CREATE INDEX idx_flat_btree_stu ON results_flat (student_id);",
            "CREATE INDEX idx_flat_btree_sem ON results_flat (semester_id);"
        ]
    },
    {
        "name": "3_Hash_Index",
        "3nf": [
            "CREATE INDEX idx_3nf_hash_stu ON results_3nf USING HASH (student_id);"
        ],
        "flat": [
            "CREATE INDEX idx_flat_hash_stu ON results_flat USING HASH (student_id);"
        ]
    },
    {
        "name": "4_Composite_Index",
        "3nf": [
            "CREATE INDEX idx_3nf_comp ON results_3nf (student_id, semester_id);"
        ],
        "flat": [
            "CREATE INDEX idx_flat_comp ON results_flat (student_id, semester_id);"
        ]
    },
    {
        "name": "5_Covering_Index",
        "3nf": [
            "CREATE INDEX idx_3nf_cov ON results_3nf (student_id, semester_id) INCLUDE (marks, grade);"
        ],
        "flat": [
            "CREATE INDEX idx_flat_cov ON results_flat (student_id, semester_id) INCLUDE (marks, grade);"
        ]
    }
]

ALL_SECONDARY_INDEXES = [
    "idx_3nf_btree_stu", "idx_3nf_btree_sem", "idx_3nf_hash_stu", "idx_3nf_comp", "idx_3nf_cov",
    "idx_flat_btree_stu", "idx_flat_btree_sem", "idx_flat_hash_stu", "idx_flat_comp", "idx_flat_cov"
]

def drop_secondary_indexes(cur):
    for idx in ALL_SECONDARY_INDEXES:
        cur.execute(f"DROP INDEX IF EXISTS {idx};")

def extract_scan_nodes(node, target_table):
    nodes = []
    if node.get("Relation Name") == target_table:
        nodes.append(node.get("Node Type", "Unknown"))
    elif "Index Name" in node and target_table.split("_")[1] in node.get("Index Name", ""):
        nodes.append(node.get("Node Type", "Unknown"))
    for child in node.get("Plans", []):
        nodes.extend(extract_scan_nodes(child, target_table))
    return nodes

def run_explain_query(cur, sql, param_list, target_table):
    # Warm-up run
    cur.execute(sql, param_list[0])
    cur.fetchall()

    exec_times = []
    shared_hits = []
    shared_reads = []
    scan_type = ""

    for params in param_list:
        cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
        plan_data = cur.fetchone()[0][0]
        exec_times.append(plan_data["Execution Time"])
        top_plan = plan_data["Plan"]
        shared_hits.append(top_plan.get("Shared Hit Blocks", 0))
        shared_reads.append(top_plan.get("Shared Read Blocks", 0))
        if not scan_type:
            nodes = extract_scan_nodes(top_plan, target_table)
            scan_type = " -> ".join(dict.fromkeys(nodes)) if nodes else top_plan.get("Node Type", "")

    return (
        round(sum(exec_times) / len(exec_times), 3),
        round(sum(shared_hits) / len(shared_hits), 1),
        round(sum(shared_reads) / len(shared_reads), 1),
        scan_type
    )

def get_text_explain(cur, sql, params):
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
    return "\n".join(row[0] for row in cur.fetchall())

def main():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*), COALESCE(MAX(result_id), 0) FROM results_3nf;")
    total_rows, max_id = cur.fetchone()
    print(f"\n=== বেঞ্চমার্ক শুরু হচ্ছে (মোট রো: {total_rows:,}) ===\n")

    records = []
    explain_logs = [f"EXPLAIN ANALYZE LOGS FOR {total_rows:,} ROWS\n" + "=" * 60 + "\n"]

    # Prepare synthetic write rows
    write_rows_3nf = [(max_id + i, (i % 90000) + 1, (i % 500) + 1, (i % 20) + 1, 78.50, "A") for i in range(1, WRITE_BATCH_SIZE + 1)]
    write_rows_flat = [(max_id + i, (i % 90000) + 1, f"Student_{i}", "CSE", (i % 500) + 1, "CSE101", "Course_Title_1", 3.0, (i % 20) + 1, "Spring_2025", 78.50, "A") for i in range(1, WRITE_BATCH_SIZE + 1)]

    for cfg in INDEX_CONFIGS:
        cfg_name = cfg["name"]
        print(f"--- কনফিগারেশন চলছে: {cfg_name} ---")
        drop_secondary_indexes(cur)

        for schema_type, table_name, ddl_list in [("3NF", "results_3nf", cfg["3nf"]), ("1NF_Flat", "results_flat", cfg["flat"])]:
            # ১. Index তৈরি ও Build Time মাপা
            t0 = time.perf_counter()
            for ddl in ddl_list:
                cur.execute(ddl)
            build_time_ms = round((time.perf_counter() - t0) * 1000, 2)

            # Visibility Map আপডেট (Covering Index-এর Index Only Scan নিশ্চিত করতে)
            cur.execute(f"VACUUM ANALYZE {table_name};")

            # ২. Storage Footprint (Table Size ও Index Size) মাপা
            cur.execute(f"SELECT pg_relation_size('{table_name}') / (1024.0 * 1024.0), pg_indexes_size('{table_name}') / (1024.0 * 1024.0);")
            table_mb, index_mb = [round(float(x), 2) for x in cur.fetchone()]

            # ৩. Fixed Query Set চালানো (Q1 - Q4)
            q1_sql = f"SELECT result_id, course_id, semester_id, marks, grade FROM {table_name} WHERE student_id = %s;"
            q1_params = [(s,) for s in TEST_STUDENTS]

            q2_sql = f"SELECT result_id, course_id, marks, grade FROM {table_name} WHERE student_id = %s AND semester_id = %s;"
            q2_params = list(zip(TEST_STUDENTS, TEST_SEMESTERS))

            q3_sql = f"SELECT marks, grade FROM {table_name} WHERE student_id = %s AND semester_id = %s;"
            q3_params = list(zip(TEST_STUDENTS, TEST_SEMESTERS))

            if schema_type == "3NF":
                q4_sql = """
                    SELECT s.department, sem.semester_name, COUNT(*) AS total_students, ROUND(AVG(r.marks), 2) AS avg_marks
                    FROM results_3nf r
                    JOIN students s ON r.student_id = s.student_id
                    JOIN courses c ON r.course_id = c.course_id
                    JOIN semesters sem ON r.semester_id = sem.semester_id
                    WHERE r.semester_id = %s
                    GROUP BY s.department, sem.semester_name;
                """
            else:
                q4_sql = """
                    SELECT department, semester_name, COUNT(*) AS total_students, ROUND(AVG(marks), 2) AS avg_marks
                    FROM results_flat
                    WHERE semester_id = %s
                    GROUP BY department, semester_name;
                """
            q4_params = [(sem,) for sem in TEST_SEMESTERS]

            queries = [
                ("Q1_Point_Lookup", q1_sql, q1_params),
                ("Q2_Multi_Filter", q2_sql, q2_params),
                ("Q3_Covering_Query", q3_sql, q3_params),
                ("Q4_Analytical_Join", q4_sql, q4_params)
            ]

            for q_name, q_sql, q_p in queries:
                avg_ms, hit_blk, read_blk, scan_plan = run_explain_query(cur, q_sql, q_p, table_name)
                records.append({
                    "Row_Count": total_rows,
                    "Schema": schema_type,
                    "Index_Config": cfg_name,
                    "Query": q_name,
                    "Exec_Time_ms": avg_ms,
                    "Scan_Type": scan_plan,
                    "Shared_Hit_Blocks": hit_blk,
                    "Shared_Read_Blocks": read_blk,
                    "Table_Size_MB": table_mb,
                    "Index_Size_MB": index_mb,
                    "Index_Build_ms": build_time_ms,
                    "Write_2K_Rows_ms": None
                })
                if q_name in ("Q1_Point_Lookup", "Q3_Covering_Query"):
                    explain_logs.append(f"[{schema_type} | {cfg_name} | {q_name}]\n{get_text_explain(cur, q_sql, q_p[0])}\n" + "-" * 50 + "\n")

            # ৪. Write Overhead Test (2,000 রো INSERT টাইম মাপা ও রোলব্যাক/ক্লিনআপ)
            conn.autocommit = False
            t_w0 = time.perf_counter()
            if schema_type == "3NF":
                execute_values(cur, "INSERT INTO results_3nf (result_id, student_id, course_id, semester_id, marks, grade) VALUES %s", write_rows_3nf, page_size=500)
            else:
                execute_values(cur, "INSERT INTO results_flat (result_id, student_id, student_name, department, course_id, course_code, course_title, credit, semester_id, semester_name, marks, grade) VALUES %s", write_rows_flat, page_size=500)
            conn.commit()
            write_ms = round((time.perf_counter() - t_w0) * 1000, 2)

            # টেবিলের রো সংখ্যা অপরিবর্তিত রাখতে অস্থায়ী টেস্ট রো মুছে ফেলা
            cur.execute(f"DELETE FROM {table_name} WHERE result_id > {max_id};")
            conn.commit()
            conn.autocommit = True

            records.append({
                "Row_Count": total_rows,
                "Schema": schema_type,
                "Index_Config": cfg_name,
                "Query": "Q5_Write_2K_Insert",
                "Exec_Time_ms": write_ms,
                "Scan_Type": "INSERT",
                "Shared_Hit_Blocks": 0,
                "Shared_Read_Blocks": 0,
                "Table_Size_MB": table_mb,
                "Index_Size_MB": index_mb,
                "Index_Build_ms": build_time_ms,
                "Write_2K_Rows_ms": write_ms
            })

    # ডেটাবেস পরিষ্কার অবস্থায় রাখা (পরবর্তী স্কেল ডেটা লোডের জন্য)
    drop_secondary_indexes(cur)
    cur.close()
    conn.close()

    # CSV ফাইলে সেভ করা (একই Row_Count আগে থাকলে আপডেট হবে)
    df_new = pd.DataFrame(records)
    csv_file = "benchmark_results.csv"
    if os.path.exists(csv_file):
        df_old = pd.read_csv(csv_file)
        df_old = df_old[df_old["Row_Count"] != total_rows]
        df_final = pd.concat([df_old, df_new], ignore_index=True)
    else:
        df_final = df_new
    df_final.to_csv(csv_file, index=False)

    plan_file = f"explain_plans_{total_rows}.txt"
    with open(plan_file, "w", encoding="utf-8") as f:
        f.writelines(explain_logs)

    print(f"\n=== {total_rows:,} রো-এর বেঞ্চমার্ক সম্পন্ন! ===")
    print(f"ফলাফল সেভ হয়েছে: {csv_file} এবং {plan_file}\n")
    summary = df_new.pivot_table(index=["Schema", "Index_Config"], columns="Query", values="Exec_Time_ms")
    print(summary.to_string())

if __name__ == "__main__":
    main()
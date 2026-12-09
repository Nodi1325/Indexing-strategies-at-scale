import os
import pandas as pd
import matplotlib.pyplot as plt

CSV_FILE = "benchmark_results.csv"

if not os.path.exists(CSV_FILE):
    raise FileNotFoundError("benchmark_results.csv পাওয়া যায়নি! আগে benchmark.py রান করো।")

df = pd.read_csv(CSV_FILE)
scales = sorted(df["Row_Count"].unique())
max_scale = max(scales)

print("\n========================================================")
print(f"রেকর্ডকৃত ডেটাসেট স্কেলসমূহ: {[f'{s:,}' for s in scales]}")
print("========================================================\n")

# ১. Storage Footprint (Table Size ও Index Size) সামারি
print(f"--- ১. Storage Footprint & Index Build Time ({max_scale:,} Rows) ---")
storage_df = df[df["Row_Count"] == max_scale][
    ["Schema", "Index_Config", "Table_Size_MB", "Index_Size_MB", "Index_Build_ms"]
].drop_duplicates()
print(storage_df.to_string(index=False))

# ২. EXPLAIN ANALYZE Scan Type সামারি
print(f"\n--- ২. EXPLAIN ANALYZE Scan Plans ({max_scale:,} Rows) ---")
scan_df = df[(df["Row_Count"] == max_scale) & (df["Query"] != "Q5_Write_2K_Insert")].pivot_table(
    index=["Schema", "Index_Config"], columns="Query", values="Scan_Type", aggfunc="first"
)
print(scan_df.to_string())

# গ্রাফের স্টাইল সেটআপ
plt.rcParams["figure.figsize"] = (9, 5.5)
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.3

# ==============================================================================
# CHART 1: Scale অনুযায়ী Single B-Tree vs Composite vs Covering (Q3 Latency)
# ==============================================================================
fig, ax = plt.subplots()
target_indexes = ["2_Single_BTree", "4_Composite_Index", "5_Covering_Index"]
labels_map = {
    "2_Single_BTree": "Single-Column B-Tree",
    "4_Composite_Index": "Composite Index (student_id, semester_id)",
    "5_Covering_Index": "Covering Index (INCLUDE marks, grade)"
}

q3_3nf = df[(df["Schema"] == "3NF") & (df["Query"] == "Q3_Covering_Query") & (df["Index_Config"].isin(target_indexes))]
for idx_name in target_indexes:
    sub = q3_3nf[q3_3nf["Index_Config"] == idx_name].sort_values("Row_Count")
    ax.plot([f"{int(x/1000)}K" if x < 1_000_000 else f"{x/1_000_000:.1f}M" for x in sub["Row_Count"]],
            sub["Exec_Time_ms"], marker="o", linewidth=2.2, label=labels_map[idx_name])

ax.set_title("Q3 Covering Query Latency Across Scale (3NF Schema)", fontsize=13, fontweight="bold")
ax.set_xlabel("Dataset Scale (Number of Rows)", fontsize=11)
ax.set_ylabel("Execution Time (ms) — Lower is Better", fontsize=11)
ax.legend()
plt.tight_layout()
plt.savefig("chart1_scaling_inflection.png", dpi=300)
plt.close()

# ==============================================================================
# CHART 2: Max Scale-এ ৪টি Index Type-এর তুলনা (Q1, Q2, Q3)
# ==============================================================================
sub_max = df[(df["Row_Count"] == max_scale) & (df["Schema"] == "3NF") &
             (df["Index_Config"] != "1_No_Index") &
             (df["Query"].isin(["Q1_Point_Lookup", "Q2_Multi_Filter", "Q3_Covering_Query"]))]

piv_q = sub_max.pivot(index="Query", columns="Index_Config", values="Exec_Time_ms")
ax = piv_q.plot(kind="bar", width=0.75)
ax.set_title(f"Index Performance Comparison at {max_scale:,} Rows (3NF)", fontsize=13, fontweight="bold")
ax.set_xlabel("Query Workload", fontsize=11)
ax.set_ylabel("Execution Time (ms) — Lower is Better", fontsize=11)
plt.xticks(rotation=0)
plt.legend(title="Index Type")
plt.tight_layout()
plt.savefig("chart2_index_comparison.png", dpi=300)
plt.close()

# ==============================================================================
# CHART 3: 1NF (Denormalized) vs 3NF (Normalized) — Read Join (Q4) vs Write (Q5)
# ==============================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

# Q4 Analytical Join
q4_data = df[(df["Row_Count"] == max_scale) & (df["Query"] == "Q4_Analytical_Join")].pivot(
    index="Index_Config", columns="Schema", values="Exec_Time_ms"
)
q4_data.plot(kind="bar", ax=ax1, width=0.7)
ax1.set_title(f"Q4 Analytical/JOIN Latency ({max_scale:,} Rows)", fontsize=11, fontweight="bold")
ax1.set_ylabel("Execution Time (ms)")
ax1.set_xlabel("")
ax1.tick_params(axis="x", rotation=25)

# Q5 Write Overhead
q5_data = df[(df["Row_Count"] == max_scale) & (df["Query"] == "Q5_Write_2K_Insert")].pivot(
    index="Index_Config", columns="Schema", values="Exec_Time_ms"
)
q5_data.plot(kind="bar", ax=ax2, width=0.7)
ax2.set_title(f"Q5 Bulk Write (2,000 Inserts) Overhead ({max_scale:,} Rows)", fontsize=11, fontweight="bold")
ax2.set_ylabel("Insert Time (ms)")
ax2.set_xlabel("")
ax2.tick_params(axis="x", rotation=25)

plt.tight_layout()
plt.savefig("chart3_1nf_vs_3nf_tradeoff.png", dpi=300)
plt.close()

# ==============================================================================
# CHART 4: Storage Footprint (Table Size vs Index Size in MB)
# ==============================================================================
stor_piv = storage_df.pivot(index="Index_Config", columns="Schema", values="Index_Size_MB")
ax = stor_piv.plot(kind="bar", width=0.7)
ax.set_title(f"Index Storage Overhead (MB) at {max_scale:,} Rows", fontsize=13, fontweight="bold")
ax.set_xlabel("Index Configuration", fontsize=11)
ax.set_ylabel("Index Size on Disk (MB)", fontsize=11)
plt.xticks(rotation=20)
plt.tight_layout()
plt.savefig("chart4_storage_footprint.png", dpi=300)
plt.close()

print("\nসফলভাবে ৪টি চার্ট তৈরি হয়েছে:")
print("1. chart1_scaling_inflection.png")
print("2. chart2_index_comparison.png")
print("3. chart3_1nf_vs_3nf_tradeoff.png")
print("4. chart4_storage_footprint.png\n")
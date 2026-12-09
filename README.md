# Empirical Analysis of Index Types and Normalization Levels at Scale

### A Comparative Database Performance Study Using PostgreSQL 18

![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2018-blue)
![Python](https://img.shields.io/badge/Language-Python-yellow)
![Project](https://img.shields.io/badge/Project-DBMS-green)
![Status](https://img.shields.io/badge/Status-Completed-success)

## 📌 Project Overview

This project presents an empirical performance analysis of different database indexing strategies and normalization levels using PostgreSQL 18.

It investigates the performance trade-offs between 1NF (Denormalized) and 3NF (Normalized) database schemas across four dataset scales: 100K, 1M, 5M, and 10M records.

The study evaluates five indexing configurations and measures query execution time, storage overhead, query execution plans, and bulk insert performance.

## 🎯 Objectives

- Identify the scaling point where advanced indexes outperform standard B-Tree indexes.
- Compare 1NF and 3NF database architectures.
- Evaluate five different indexing strategies.
- Measure query execution latency and storage overhead.
- Analyze PostgreSQL execution plans.
- Develop a practical database architecture decision matrix.

## 🛠️ Technologies Used

- PostgreSQL 18
- Python 3
- psycopg2-binary
- Pandas
- Matplotlib
- pgAdmin 4
- Visual Studio Code

## 🗄️ Database Architecture

The project uses a University Examination Results System.

### 1. 1NF (Denormalized Schema)

A single flat table stores student, course, semester, and examination result information.

### 2. 3NF (Normalized Schema)

The normalized architecture consists of:

- Students
- Courses
- Semesters
- Examination Results

This structure reduces redundant data and organizes information through relational keys.

## 📊 Dataset Scale

| Dataset | Records |
|---|---:|
| 100K | 100,000 |
| 1M | 1,000,000 |
| 5M | 5,000,000 |
| 10M | 10,000,000 |

## ⚡ Indexing Strategies

Five indexing configurations were evaluated:

1. No Secondary Index
2. Single-Column B-Tree Index
3. Hash Index
4. Composite Index
5. Covering Index (INCLUDE)

## 🔬 Benchmarking Methodology

The experimental workflow consists of three stages:

1. **Data Generation:** Generate synthetic university records and populate database tables.
2. **Automated Benchmarking:** Create indexes, execute queries, and collect performance measurements.
3. **Statistical Analysis:** Analyze benchmark results and generate visualizations using Python.

### Query Workloads

- Q1: Point Lookup
- Q2: Multi-Filter Query
- Q3: Covering Query
- Q4: Analytical Join and Aggregation
- Q5: Bulk Insert Test (2,000 records)

## 📈 Key Experimental Findings

### Index Performance

- Composite Index achieved an 8.3x speedup over Single-Column B-Tree for the multi-predicate workload at 10M records.
- Covering Index achieved 3.65x faster point lookups compared with Single-Column B-Tree.
- Composite Index required less storage than separate Single-Column B-Tree indexes in the reported 10M-row comparison.

### Normalization Performance

- 3NF demonstrated 2.2x–3.3x faster analytical aggregations at 10M records.
- 3NF achieved approximately 2.2x faster bulk insert performance than 1NF in the reported experiment.

## 🏆 Architectural Decision Matrix

| Workload | Recommended Approach |
|---|---|
| Point Lookups | B-Tree / Covering Index |
| Multi-Column Filtering | Composite Index |
| Analytical Queries | 3NF Schema |
| Large-Scale Data Management | 3NF Schema |

## 📉 Performance Visualizations

The project includes analytical charts covering:

- Scaling Inflection Point
- Index Performance Comparison
- 1NF vs. 3NF Performance Trade-offs
- Storage Overhead Analysis

## ⚠️ Limitations

- Experiments were conducted on a single-node local PostgreSQL instance.
- Synthetic records followed uniform random distributions.
- Write testing focused on batch INSERT operations rather than concurrent UPDATE and DELETE workloads.

## 🔮 Future Work

- Extend benchmarking to 100 million records.
- Evaluate table partitioning and BRIN indexes.
- Investigate partial and expression indexes.
- Perform concurrent OLTP benchmarking.
- Analyze different transaction isolation levels.

## 📂 Project Files

- `generate_data.py` – Synthetic data generation.
- `benchmark.py` – Automated database benchmarking.
- `plot_results.py` – Performance visualization.
- `benchmark_results.csv` – Experimental results.
- `charts/` – Performance charts.
- `docs/` – Project documentation.

## 👨‍💻 Author

**Nodi1325**

Department of Computer Science and Engineering  
Daffodil International University

## 📚 Project Type

Academic Database Management System Project.


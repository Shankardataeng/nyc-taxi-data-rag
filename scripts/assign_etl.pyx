
import os
import duckdb
import great_expectations as gx

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from delta import configure_spark_with_delta_pip

builder = (
	SparkSession.builder
	.appName("NYC-Taxi-ELT")
	.master("local[*]")
	.config("spark.driver.memory", "3g")
	.config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
	.config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
)

spark = configure_spark_with_delta_pip(builder).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
print("Step 1 Done")


raw_df = spark.read.parquet("data/raw/yellow_tripdata_2024-01.parquet")
print("row_count:", raw_df.count())



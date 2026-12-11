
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

silver_df =(
    raw_df.withColumn("pickup_date", F.to_date(F.col("tpep_pickup_datetime")))
    .filter(
        (F.col("pickup_date") >= "2024-01-01") & (F.col("pickup_date") <= "2024-01-31") &
        (F.col("fare_amount") > 0) &
        (F.col("fare_amount")<=1000) &
        (F.col("trip_distance") > 0) &
        (F.col("passenger_count") > 0) &
		F.col("PULocationID").isNotNull()
	)
    .select(
        "tpep_pickup_datetime", "pickup_date",
		"passenger_count", "trip_distance", "PULocationID",
        "DOLocationID", "Fare_amount",
        "tip_amount", "total_amount" 
	)
)


sample_df = silver_df.limit(50000).toPandas()
context  = gx.get_context()
data_source = context.data_sources.add_pandas(name="taxi_pandas_ds")
data_asset = data_source.add_dataframe_asset(name="taxi_silver_asset")
batch_definition = data_asset.add_batch_definition_whole_dataframe(name="full_batch")
batch = batch_definition.get_batch(batch_parameters={"dataframe": sample_df})
validator = context.get_validator(batch=batch)

t1 = validator.expect_column_values_to_not_be_null(column="fare_amount")

t2 = validator.expect_column_values_to_be_between(column = "fare_amount", min_value = 0.01, max_value = 1000)

t3 = validator.expect_column_to_exist(column = "PULocationID")

assert t1.success and t2.success and t3.success, "Quality Check Failed" 

silver_path = "data/delta/silver_texi_trips"
silver_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").partitionBy("pickup_date").save(silver_path)

gold_path = "data/delta/gold_kpis"
gold_df = (
    silver_df
    .groupBy("PULocationID","pickup_date")
	.agg(
        F.count("*").alias("total_trips"),
        F.round(F.avg("Fare_amount"),2).alias("avg_fare_amount"),
        F.round(F.avg("trip_distance"), 2).alias("avg_trip_distance"),
        F.round(F.sum("total_amount"),2).alias("total_revenue")
	)
    .withColumn("row_id", F.monotonically_increasing_id())
)
gold_df.write.format("delta").mode("overwrite").save(gold_path)
spark.stop()


con = duckdb.connect()
con.execute("INSTALL delta; LOAD delta;")

result = con.execute(
    f"""
	SELECT PULocationID,
	SUM(total_trips) as trips,
    ROUND(AVG(avg_fare_amount),2) as avg_fare,
	ROUND(AVG(avg_trip_distance),2) as avg_distance
    FROM delta_scan('{os.path.abspath(gold_path)}')
    GROUP BY PULocationID
    ORDER BY trips DESC
    LIMIT 10
""").fetchdf()
print("Top 5 Taxi Zones (from DuckDB):")
print(result)
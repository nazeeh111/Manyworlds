-- Execute in a directory containing the pinned 90-case metric subset.
SET threads=2;
SET memory_limit='1500MB';
CREATE TEMP TABLE cases AS
SELECT "case" AS incident, inject_time, root_cause_service, fault
FROM read_parquet('cases.parquet') WHERE dataset='RE2-OB';
CREATE TEMP TABLE joined AS
SELECT c.incident, t.time-c.inject_time AS elapsed, t.* EXCLUDE(time,filename)
FROM read_parquet('*/metrics.parquet',union_by_name=true,filename=true) t
JOIN cases c ON split_part(t.filename,'/',-2)=c.incident
WHERE t.time-c.inject_time >= -600 AND t.time-c.inject_time < 180;
CREATE TEMP TABLE signals AS
SELECT incident, elapsed, split_part(metric,'_',1) AS service,
       split_part(metric,'_',2) AS sensor, value
FROM (UNPIVOT joined ON COLUMNS(* EXCLUDE(incident,elapsed)) INTO NAME metric VALUE value)
WHERE split_part(metric,'_',2) IN ('cpu','mem','diskio','socket','latency-90','error') AND isfinite(value);
CREATE TEMP TABLE baseline AS
SELECT incident, service, sensor, median(value) AS center,
       greatest(1.4826*mad(value),abs(median(value))*0.05,0.1*stddev_pop(value),1e-9) AS scale
FROM signals WHERE elapsed<0 GROUP BY ALL;
CREATE TEMP TABLE bins AS
SELECT incident, service, sensor, CAST(floor(elapsed/15) AS INTEGER) AS bucket, median(value) AS agg
FROM signals WHERE elapsed>=0 GROUP BY ALL;
COPY (
SELECT b.incident, b.service, b.bucket, max(abs(agg-center)/scale) AS z
FROM bins b JOIN baseline r USING (incident,service,sensor)
JOIN (SELECT incident, service FROM baseline WHERE sensor='cpu') q USING (incident,service)
GROUP BY ALL ORDER BY b.incident, b.service, b.bucket
) TO 'zscores.csv' (HEADER, DELIMITER ',');
COPY (SELECT incident,root_cause_service,fault,inject_time FROM cases ORDER BY incident)
TO 'labels.csv' (HEADER, DELIMITER ',');

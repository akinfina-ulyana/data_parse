{{ config(materialized='table') }}

SELECT
    craft,
    count() AS people_count,
    max(_inserted_at) AS last_update
FROM people
GROUP BY craft
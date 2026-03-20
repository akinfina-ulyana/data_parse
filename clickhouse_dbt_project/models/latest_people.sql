{{ config(materialized='view') }}

SELECT *
FROM people
WHERE _inserted_at = (SELECT max(_inserted_at) FROM people)
-- Gold layer: one row per recall event, with the most severe class and the number of products
CREATE OR REPLACE VIEW `fda-drug-recalls.fda_recalls.events` AS
WITH event_agg AS (
  SELECT
    event_id,
    ANY_VALUE(recalling_firm) AS recalling_firm,
    ANY_VALUE(firm_norm) AS firm_norm,
    ANY_VALUE(country) AS country,
    MIN(recall_initiation_date) AS recall_initiation_date,
    MIN(report_date) AS report_date,
    COUNT(*) AS n_products,
    COUNT(DISTINCT cause_family) AS n_cause_families,
    ANY_VALUE(source_last_updated) AS source_last_updated,
    MIN(
      CASE classification
        WHEN 'Class I' THEN 1
        WHEN 'Class II' THEN 2
        WHEN 'Class III' THEN 3
        ELSE 4
      END
    ) AS most_severe_rank
  FROM `fda-drug-recalls.fda_recalls.recalls_classified`
  GROUP BY event_id
)

SELECT
  *,
  CASE most_severe_rank
    WHEN 1 THEN 'Class I'
    WHEN 2 THEN 'Class II'
    WHEN 3 THEN 'Class III'
    ELSE 'Not Yet Classified'
  END AS most_severe_class
FROM event_agg;
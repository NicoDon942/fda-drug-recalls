-- Gold layer: one row per recall event x cause family,
-- with the number of products and the most severe class for this cause
CREATE OR REPLACE VIEW `fda-drug-recalls.fda_recalls.event_causes` AS
WITH cause_agg AS (
  SELECT
    event_id,
    cause_family,
    ANY_VALUE(firm_norm) AS firm_norm,
    ANY_VALUE(country) AS country,
    MIN(recall_initiation_date) AS recall_initiation_date,
    MIN(report_date) AS report_date,
    COUNT(*) AS n_products,
    MIN(
      CASE classification
        WHEN 'Class I' THEN 1
        WHEN 'Class II' THEN 2
        WHEN 'Class III' THEN 3
        ELSE 4
      END
    ) AS most_severe_rank
  FROM `fda-drug-recalls.fda_recalls.recalls_classified`
  GROUP BY event_id, cause_family
)

SELECT
  *,
  CASE most_severe_rank
    WHEN 1 THEN 'Class I'
    WHEN 2 THEN 'Class II'
    WHEN 3 THEN 'Class III'
    ELSE 'Not Yet Classified'
  END AS most_severe_class
FROM cause_agg;
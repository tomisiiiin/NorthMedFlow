-- =========================================================
-- Cosmetic cleanup: drop "(Synthetic)" from facility names
-- =========================================================
-- The Week 1 seed data (20260925161403_seed_base_data.sql) baked
-- "(Synthetic)" straight into each facility's name, as a reminder that
-- these are placeholder institution names, not real health centres.
--
-- That reminder is still true and still worth keeping, but the facility
-- name gets echoed in full sentences all over the app (dashboard rows,
-- shipment-plan recommendations, risk-view labels), so the suffix ended
-- up repeating in every single sentence about a facility instead of being
-- said once. The "this is demo data" notice now lives in one place
-- instead (the "Demo data" badge in the site header), so it is no longer
-- needed on every name.
--
-- No column, constraint or other schema changes - this only trims text
-- already present on five existing rows.

UPDATE public.facilities
SET name = regexp_replace(name, '\s*\(Synthetic\)\s*$', '')
WHERE name LIKE '% (Synthetic)';

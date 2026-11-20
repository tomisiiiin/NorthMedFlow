-- =========================================================
-- SCRUM-45: inputs for the shipment optimization engine
-- =========================================================
-- Adds the two inputs the optimizer needs that the schema did not have:
--   1. medical_products.unit_weight_kg - shipping weight of one unit as stocked
--      (one box, pack, bottle, bag, roll or container).
--   2. facilities.weekly_shipment_capacity_kg - cargo weight available to each
--      facility on its weekly scheduled shipment.
--
-- ALL VALUES BELOW ARE SYNTHETIC. They are plausible estimates chosen for
-- development, not measured or sourced figures. Each column has a companion
-- *_is_synthetic flag (default true) so this can never be mistaken for real data;
-- set the flag to false only when a value is replaced with a real figure.
--
-- How capacities were sized (see docs/optimization-formulation.md, section 6):
-- capacity = 1.10 x the facility's expected weekly demand weight, rounded to the
-- nearest 25 kg. That covers average demand but not a backlog or a demand spike,
-- so the capacity constraint binds exactly when prioritization matters.

-- ---------------------------------------------------------
-- 1. Product unit weights
-- ---------------------------------------------------------

ALTER TABLE public.medical_products
    ADD COLUMN unit_weight_kg double precision NOT NULL DEFAULT 1.0,
    ADD COLUMN unit_weight_is_synthetic boolean NOT NULL DEFAULT true,
    ADD CONSTRAINT medical_products_unit_weight_positive
        CHECK (unit_weight_kg > 0);

UPDATE public.medical_products
SET unit_weight_kg = CASE name
    WHEN 'Disposable Surgical Gloves' THEN 0.6   -- box of 100
    WHEN 'Nitrile Examination Gloves' THEN 0.6   -- box of 100
    WHEN 'Surgical Masks'             THEN 0.3   -- box of 50
    WHEN 'N95 Respirators'            THEN 0.4   -- box of 20
    WHEN 'Disposable Gowns'           THEN 1.5   -- pack of 10
    WHEN 'Alcohol Prep Pads'          THEN 0.5   -- box of 200
    WHEN 'Hand Sanitizer'             THEN 0.6   -- 500 mL bottle
    WHEN 'Sterile Gauze'              THEN 0.3   -- pack
    WHEN 'Adhesive Bandages'          THEN 0.2   -- box
    WHEN 'Medical Tape'               THEN 0.1   -- roll
    WHEN 'Syringes'                   THEN 0.8   -- box of 100
    WHEN 'Needles'                    THEN 0.4   -- box of 100
    WHEN 'IV Fluid Bags'              THEN 1.1   -- 1 L bag
    WHEN 'IV Administration Sets'     THEN 0.9   -- pack of 10
    WHEN 'Saline Flushes'             THEN 0.5   -- box of 30
    WHEN 'Disposable Face Shields'    THEN 1.0   -- box of 24
    WHEN 'Thermometer Covers'         THEN 0.3   -- box
    WHEN 'Disposable Underpads'       THEN 1.2   -- pack of 10
    WHEN 'Specimen Collection Tubes'  THEN 0.7   -- box of 100
    WHEN 'Sharps Disposal Containers' THEN 1.0   -- one container
    ELSE unit_weight_kg
END;

COMMENT ON COLUMN public.medical_products.unit_weight_kg IS
    'Shipping weight (kg) of one stocked unit. SYNTHETIC estimate (SCRUM-45) unless unit_weight_is_synthetic is false.';
COMMENT ON COLUMN public.medical_products.unit_weight_is_synthetic IS
    'True while unit_weight_kg is a synthetic development value rather than a real measured weight.';

-- ---------------------------------------------------------
-- 2. Facility weekly shipment capacity
-- ---------------------------------------------------------
-- Nullable on purpose: a facility added later without a capacity is reported
-- by the optimizer as missing an input, rather than silently given a default.

ALTER TABLE public.facilities
    ADD COLUMN weekly_shipment_capacity_kg double precision,
    ADD COLUMN capacity_is_synthetic boolean NOT NULL DEFAULT true,
    ADD CONSTRAINT facilities_capacity_positive
        CHECK (weekly_shipment_capacity_kg IS NULL OR weekly_shipment_capacity_kg > 0);

UPDATE public.facilities
SET weekly_shipment_capacity_kg = CASE community
    WHEN 'Iqaluit'     THEN 950    -- expected weekly demand ~868 kg
    WHEN 'Yellowknife' THEN 1050   -- ~955 kg
    WHEN 'Whitehorse'  THEN 1100   -- ~998 kg
    WHEN 'Inuvik'      THEN 725    -- ~651 kg
    WHEN 'Churchill'   THEN 775    -- ~694 kg
    ELSE weekly_shipment_capacity_kg
END;

COMMENT ON COLUMN public.facilities.weekly_shipment_capacity_kg IS
    'Cargo weight (kg) available to this facility per weekly shipment. SYNTHETIC (SCRUM-45): 1.10 x expected weekly demand weight.';
COMMENT ON COLUMN public.facilities.capacity_is_synthetic IS
    'True while weekly_shipment_capacity_kg is a synthetic development value rather than a real carrier allocation.';

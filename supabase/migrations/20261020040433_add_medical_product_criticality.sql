
-- Add VEN criticality classification to synthetic medical products.
ALTER TABLE public.medical_products
ADD COLUMN criticality TEXT NOT NULL DEFAULT 'essential'
CHECK (criticality IN ('vital', 'essential', 'non_essential'));

-- Classify all 20 seeded products using the team's proposed VEN split.
UPDATE public.medical_products
SET criticality = CASE name
    WHEN 'N95 Respirators' THEN 'vital'
    WHEN 'IV Fluid Bags' THEN 'vital'
    WHEN 'IV Administration Sets' THEN 'vital'
    WHEN 'Syringes' THEN 'vital'
    WHEN 'Needles' THEN 'vital'
    WHEN 'Sharps Disposal Containers' THEN 'vital'

    WHEN 'Disposable Surgical Gloves' THEN 'essential'
    WHEN 'Nitrile Examination Gloves' THEN 'essential'
    WHEN 'Surgical Masks' THEN 'essential'
    WHEN 'Disposable Gowns' THEN 'essential'
    WHEN 'Alcohol Prep Pads' THEN 'essential'
    WHEN 'Hand Sanitizer' THEN 'essential'
    WHEN 'Sterile Gauze' THEN 'essential'
    WHEN 'Saline Flushes' THEN 'essential'
    WHEN 'Disposable Face Shields' THEN 'essential'
    WHEN 'Specimen Collection Tubes' THEN 'essential'

    WHEN 'Adhesive Bandages' THEN 'non_essential'
    WHEN 'Medical Tape' THEN 'non_essential'
    WHEN 'Thermometer Covers' THEN 'non_essential'
    WHEN 'Disposable Underpads' THEN 'non_essential'

    ELSE criticality
END;

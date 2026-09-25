-- NorthMedFlow synthetic base data
-- Geographic locations are real Northern Canadian communities.
-- Facility and product records are synthetic.

-- =========================================================
-- 1. SYNTHETIC FACILITIES
-- =========================================================

insert into public.facilities
    (name, community, province_territory, latitude, longitude)
values
    ('Iqaluit Community Health Centre (Synthetic)', 'Iqaluit', 'Nunavut', 63.7467, -68.5170),
    ('Yellowknife Community Health Centre (Synthetic)', 'Yellowknife', 'Northwest Territories', 62.4540, -114.3718),
    ('Whitehorse Community Health Centre (Synthetic)', 'Whitehorse', 'Yukon', 60.7212, -135.0568),
    ('Inuvik Community Health Centre (Synthetic)', 'Inuvik', 'Northwest Territories', 68.3607, -133.7230),
    ('Churchill Community Health Centre (Synthetic)', 'Churchill', 'Manitoba', 58.7684, -94.1650);


-- =========================================================
-- 2. SYNTHETIC MEDICAL PRODUCTS
-- =========================================================

insert into public.medical_products
    (name, category, unit)
values
    ('Disposable Surgical Gloves', 'PPE', 'box'),
    ('Nitrile Examination Gloves', 'PPE', 'box'),
    ('Surgical Masks', 'PPE', 'box'),
    ('N95 Respirators', 'PPE', 'box'),
    ('Disposable Gowns', 'PPE', 'pack'),
    ('Alcohol Prep Pads', 'Infection Control', 'box'),
    ('Hand Sanitizer', 'Infection Control', 'bottle'),
    ('Sterile Gauze', 'Wound Care', 'pack'),
    ('Adhesive Bandages', 'Wound Care', 'box'),
    ('Medical Tape', 'Wound Care', 'roll'),
    ('Syringes', 'Medical Supplies', 'box'),
    ('Needles', 'Medical Supplies', 'box'),
    ('IV Fluid Bags', 'IV Supplies', 'bag'),
    ('IV Administration Sets', 'IV Supplies', 'pack'),
    ('Saline Flushes', 'IV Supplies', 'box'),
    ('Disposable Face Shields', 'PPE', 'box'),
    ('Thermometer Covers', 'Diagnostic Supplies', 'box'),
    ('Disposable Underpads', 'Patient Care', 'pack'),
    ('Specimen Collection Tubes', 'Laboratory Supplies', 'box'),
    ('Sharps Disposal Containers', 'Safety', 'unit');
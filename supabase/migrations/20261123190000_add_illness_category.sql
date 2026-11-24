-- Add illness-category classification to medical products (SCRUM-62).
-- Separate from the existing VEN criticality tier and the existing free-text
-- "category" (which describes the kind of supply, e.g. PPE or Wound Care,
-- not the illness it treats). NULL means "not illness specific," which is
-- correct for most of the existing 20 synthetic supplies: gloves, masks,
-- gauze and sharps containers are used regardless of diagnosis.
ALTER TABLE public.medical_products
ADD COLUMN illness_category TEXT
CHECK (illness_category IN ('infectious', 'trauma', 'oncology', 'chronic', 'respiratory') OR illness_category IS NULL);

-- The 20 existing supplies stay NULL (general supplies, not illness specific).
-- Add a small number of illness-specific products so the new weighting and
-- cold-start fallback have something real to apply to. Synthetic, like the
-- rest of the catalog.
INSERT INTO public.medical_products
    (name, category, unit, criticality, illness_category)
VALUES
    ('Oral Chemotherapy Tablets', 'Medication', 'bottle', 'vital', 'oncology'),
    ('Broad-Spectrum Antibiotics', 'Medication', 'box', 'vital', 'infectious'),
    ('Insulin', 'Medication', 'vial', 'vital', 'chronic');

-- Give Iqaluit Community Health Centre a zero-stock inventory record for the
-- new chemotherapy product, with no usage history behind it yet. This is the
-- actual scenario the cold-start fallback exists for: a facility that has
-- just started needing a product it has never shipped before.
INSERT INTO public.inventory (facility_id, product_id, quantity_on_hand, reorder_point)
SELECT f.id, p.id, 0, 0
FROM public.facilities f, public.medical_products p
WHERE f.community = 'Iqaluit'
AND p.name = 'Oral Chemotherapy Tablets';

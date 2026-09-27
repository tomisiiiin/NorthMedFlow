-- NorthMedFlow initial database schema
-- Core operational data for facilities, inventory, usage, shipments,
-- weather observations, and transportation conditions.


-- =========================================================
-- 1. FACILITIES
-- =========================================================

create table public.facilities (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    community text not null,
    province_territory text not null,
    latitude double precision,
    longitude double precision,
    created_at timestamptz not null default now()
);


-- =========================================================
-- 2. MEDICAL PRODUCTS
-- =========================================================

create table public.medical_products (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    category text not null,
    unit text not null,
    created_at timestamptz not null default now()
);


-- =========================================================
-- 3. INVENTORY
-- =========================================================

create table public.inventory (
    id uuid primary key default gen_random_uuid(),
    facility_id uuid not null references public.facilities(id) on delete cascade,
    product_id uuid not null references public.medical_products(id) on delete cascade,
    quantity_on_hand integer not null default 0,
    reorder_point integer not null default 0,
    updated_at timestamptz not null default now(),

    constraint inventory_quantity_non_negative
        check (quantity_on_hand >= 0),

    constraint inventory_reorder_point_non_negative
        check (reorder_point >= 0),

    constraint inventory_facility_product_unique
        unique (facility_id, product_id)
);


-- =========================================================
-- 4. USAGE RECORDS
-- =========================================================

create table public.usage_records (
    id uuid primary key default gen_random_uuid(),
    facility_id uuid not null references public.facilities(id) on delete cascade,
    product_id uuid not null references public.medical_products(id) on delete cascade,
    usage_date date not null,
    quantity_used integer not null,
    created_at timestamptz not null default now(),

    constraint usage_quantity_positive
        check (quantity_used > 0)
);


-- =========================================================
-- 5. SHIPMENTS
-- =========================================================

create table public.shipments (
    id uuid primary key default gen_random_uuid(),
    facility_id uuid not null references public.facilities(id) on delete cascade,
    status text not null default 'planned',
    planned_departure timestamptz,
    expected_arrival timestamptz,
    actual_arrival timestamptz,
    created_at timestamptz not null default now(),

    constraint shipments_status_check
        check (status in ('planned', 'in_transit', 'delivered', 'cancelled'))
);


-- =========================================================
-- 6. SHIPMENT ITEMS
-- =========================================================

create table public.shipment_items (
    id uuid primary key default gen_random_uuid(),
    shipment_id uuid not null references public.shipments(id) on delete cascade,
    product_id uuid not null references public.medical_products(id) on delete cascade,
    quantity integer not null,

    constraint shipment_items_quantity_positive
        check (quantity > 0),

    constraint shipment_product_unique
        unique (shipment_id, product_id)
);


-- =========================================================
-- 7. WEATHER OBSERVATIONS
-- =========================================================

create table public.weather_observations (
    id uuid primary key default gen_random_uuid(),
    location text not null,
    observed_at timestamptz not null,
    temperature_c double precision,
    precipitation_mm double precision,
    snowfall_cm double precision,
    wind_speed_kmh double precision,
    visibility_km double precision,
    weather_warning text,
    source text not null,

    constraint weather_precipitation_non_negative
        check (precipitation_mm is null or precipitation_mm >= 0),

    constraint weather_snowfall_non_negative
        check (snowfall_cm is null or snowfall_cm >= 0),

    constraint weather_wind_non_negative
        check (wind_speed_kmh is null or wind_speed_kmh >= 0),

    constraint weather_visibility_non_negative
        check (visibility_km is null or visibility_km >= 0)
);


-- =========================================================
-- 8. TRANSPORT CONDITIONS
-- =========================================================

create table public.transport_conditions (
    id uuid primary key default gen_random_uuid(),
    shipment_id uuid not null references public.shipments(id) on delete cascade,
    transport_mode text not null,
    route text not null,
    scheduled_departure timestamptz,
    scheduled_arrival timestamptz,
    available boolean not null default true,
    delay_hours double precision not null default 0,
    disruption_reason text,
    observed_at timestamptz not null default now(),

    constraint transport_delay_non_negative
        check (delay_hours >= 0),

    constraint transport_mode_check
        check (transport_mode in ('air', 'ferry', 'road', 'other'))
);


-- =========================================================
-- INDEXES
-- =========================================================

create index inventory_facility_id_idx
    on public.inventory(facility_id);

create index inventory_product_id_idx
    on public.inventory(product_id);

create index usage_records_facility_product_date_idx
    on public.usage_records(facility_id, product_id, usage_date);

create index shipments_facility_id_idx
    on public.shipments(facility_id);

create index shipment_items_shipment_id_idx
    on public.shipment_items(shipment_id);

create index shipment_items_product_id_idx
    on public.shipment_items(product_id);

create index weather_observations_location_time_idx
    on public.weather_observations(location, observed_at);

create index transport_conditions_shipment_id_idx
    on public.transport_conditions(shipment_id);

create index transport_conditions_observed_at_idx
    on public.transport_conditions(observed_at);
-- ThưKý — Khởi tạo schema Postgres + RLS cho Supabase
-- Tách riêng `pii_vault` khỏi `extractions` (chỉ chứa token `[KIND_n]`) để hạn chế rò rỉ PII.

create extension if not exists "pgcrypto";

create table if not exists public.documents (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null,
    filename text not null,
    storage_path text,
    doc_type text not null check (doc_type in ('invoice', 'contract')),
    status text not null default 'pending' check (status in ('pending', 'needs_review', 'approved')),
    is_scan boolean not null default false,
    partner_name text,
    total_amount bigint not null default 0,
    extractor_used text not null,
    masked_text text not null,
    created_at timestamptz not null default now(),
    approved_at timestamptz
);

create table if not exists public.extractions (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null references public.documents(id) on delete cascade,
    masked_fields jsonb not null,
    reconcile_checks jsonb not null default '[]'::jsonb,
    version int not null default 1,
    created_at timestamptz not null default now()
);

-- Kho PII riêng: chỉ owner hoặc service role có quyền đọc/ghi.
create table if not exists public.pii_vault (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null references public.documents(id) on delete cascade,
    owner_id uuid not null,
    token text not null,
    kind text not null check (kind in ('TEN', 'CCCD', 'SDT', 'MST', 'STK', 'EMAIL', 'DIACHI')),
    ciphertext bytea not null,
    created_at timestamptz not null default now(),
    unique (document_id, token)
);

create table if not exists public.audit_logs (
    id bigserial primary key,
    document_id uuid references public.documents(id) on delete set null,
    actor_id uuid not null,
    action text not null,
    meta jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

alter table public.documents enable row level security;
alter table public.extractions enable row level security;
alter table public.pii_vault enable row level security;
alter table public.audit_logs enable row level security;

create policy "documents_owner_all" on public.documents
    for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);

create policy "extractions_owner_all" on public.extractions
    for all using (
        exists (
            select 1 from public.documents d
            where d.id = extractions.document_id and d.owner_id = auth.uid()
        )
    );

create policy "pii_vault_owner_all" on public.pii_vault
    for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);

create policy "audit_logs_owner_select" on public.audit_logs
    for select using (auth.uid() = actor_id);

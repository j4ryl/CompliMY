// API client for CompliMY

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '';
const API_KEY = import.meta.env.VITE_API_KEY ?? 'changeme-dev-key';

const headers = (): Record<string, string> => ({
  'Content-Type': 'application/json',
  'X-API-Key': API_KEY,
});

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: headers(),
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    const target = API_BASE || 'the backend';
    throw new Error(`Backend unavailable at ${target}. Start the backend server and try again.`);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

// ── Types ───────────────────────────────────────────────────────────────────

export interface DocumentOut {
  id: string;
  title: string;
  doc_type: string | null;
  description: string | null;
  version: number;
  last_updated: string | null;
  updated_by: string | null;
}

export interface RegulationOut {
  id: string;
  source: string;
  doc_type: string;
  tier: number;
  title: string;
  published_date: string | null;
  scraped_at: string | null;
  raw_url: string | null;
  pdf_url: string | null;
  content_hash: string | null;
  full_text: string | null;
  impact_level: string | null;
  impact_summary: string | null;
  affected_doc_id: string | null;
  affected_areas: string | null;
  confidence: number | null;
  status: string | null;
  slack_sent: number | null;
  diffs?: DiffOut[];
}

export interface DiffOut {
  id: string;
  regulation_id: string;
  doc_id: string | null;
  paragraph_id: string | null;
  change_type: string | null;
  original_text: string | null;
  proposed_text: string | null;
  final_text: string | null;
  reason: string | null;
  confidence: number | null;
  status: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string | null;
}

export interface ObligationOut {
  id: string;
  title: string;
  type: string | null;
  jurisdiction: string | null;
  frequency: string | null;
  next_deadline: string | null;
  owner: string | null;
  status: string;
  regulation_id: string | null;
  form_reference: string | null;
  notes: string | null;
  priority: number;
  snoozed_reason: string | null;
  created_at: string | null;
  completed_at: string | null;
}

export interface ComplianceScore {
  score: number;
  total: number;
  compliant: number;
  overdue: number;
  pending: number;
  breakdown: {
    by_jurisdiction: Record<string, { total: number; compliant: number; overdue: number; pending: number }>;
    by_type: Record<string, { total: number; compliant: number; overdue: number; pending: number }>;
  };
}

export interface ZohoContact {
  id: string | null;
  full_name: string;
  email: string | null;
  phone: string | null;
  country_of_residence: string | null;
  date_of_birth: string | null;
  nationality: string | null;
  description: string | null;
  address?: string | null;
  account_name?: string | null;
  title?: string | null;
}

export interface KYCClientOut {
  id: string;
  account_type: string | null;
  full_name: string;
  fund_scheme: string | null;
  nationality: string | null;
  previous_nationality: string | null;
  id_number: string | null;
  date_of_birth: string | null;
  place_of_birth: string | null;
  address: string | null;
  country_of_residence: string | null;
  source_of_funds: string | null;
  investment_amount: number | null;
  purpose_of_investment: string | null;
  risk_rating: string | null;
  ai_risk_summary: string | null;
  sanctions_result: string | null;
  adverse_media_result: string | null;
  accredited_investor: number;
  rm_notes: string | null;
  status: string;
  rejection_reason: string | null;
  created_by: string | null;
  created_at: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface AuditLogOut {
  id: string;
  ts: string | null;
  entity_type: string | null;
  entity_id: string | null;
  action: string | null;
  actor: string | null;
  reason: string | null;
  confidence: number | null;
  payload: string | null;
}

export interface ComplianceStatus {
  fund: string | null;
  entity: string | null;
  total_obligations: number;
  overdue: number;
  upcoming: number;
  overdue_items: ObligationOut[];
  upcoming_items: ObligationOut[];
}

// ── Regulations ─────────────────────────────────────────────────────────────

export const regulationsApi = {
  list: (params?: { source?: string; tier?: number; impact?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.source) qs.set('source', params.source);
    if (params?.tier !== undefined) qs.set('tier', String(params.tier));
    if (params?.impact) qs.set('impact', params.impact);
    if (params?.status) qs.set('status', params.status);
    const q = qs.toString();
    return request<RegulationOut[]>('GET', `/api/regulations${q ? `?${q}` : ''}`);
  },

  get: (id: string) => request<RegulationOut>('GET', `/api/regulations/${id}`),

  triggerScrape: () => request<{ status: string; scrape_summary: unknown; lifecycle_count: number }>('POST', '/api/regulations/scrape'),

  scrapeRelevant: () => request<{ status: string; new_regulations: number; lifecycle_count: number; regulation_ids: string[] }>('POST', '/api/regulations/scrape-relevant'),

  analyse: (id: string) => request<unknown>('POST', `/api/regulations/${id}/analyse`),

  generateDiffs: (id: string) => request<{ status: string; diff_count: number; diff_ids: string[] }>('POST', `/api/regulations/${id}/generate-diffs`),

  dismiss: (id: string, reason: string) => request<unknown>('POST', `/api/regulations/${id}/dismiss`, { reason }),

  reset: () => request<{ status: string; regulations_deleted: number; diffs_deleted: number }>('POST', '/api/regulations/reset'),
};

// ── Diffs ────────────────────────────────────────────────────────────────────

export const diffsApi = {
  list: (params?: { regulation_id?: string; doc_id?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.regulation_id) qs.set('regulation_id', params.regulation_id);
    if (params?.doc_id) qs.set('doc_id', params.doc_id);
    if (params?.status) qs.set('status', params.status);
    const q = qs.toString();
    return request<DiffOut[]>('GET', `/api/diffs${q ? `?${q}` : ''}`);
  },

  accept: (diffId: string, reviewedBy: string) =>
    request<DiffOut>('POST', `/api/diffs/${diffId}/accept`, { reviewed_by: reviewedBy }),

  acceptEdited: (diffId: string, reviewedBy: string, finalText: string) =>
    request<DiffOut>('POST', `/api/diffs/${diffId}/accept-edited`, {
      reviewed_by: reviewedBy,
      final_text: finalText,
    }),

  reject: (diffId: string, reviewedBy: string, reason: string) =>
    request<DiffOut>('POST', `/api/diffs/${diffId}/reject`, {
      reviewed_by: reviewedBy,
      reason,
    }),

  undo: (diffId: string, reviewedBy: string) =>
    request<DiffOut>('POST', `/api/diffs/${diffId}/undo`, { reviewed_by: reviewedBy }),
};

// ── Obligations ──────────────────────────────────────────────────────────────

export const obligationsApi = {
  list: (params?: { jurisdiction?: string; status?: string; days_ahead?: number }) => {
    const qs = new URLSearchParams();
    if (params?.jurisdiction) qs.set('jurisdiction', params.jurisdiction);
    if (params?.status) qs.set('status', params.status);
    if (params?.days_ahead !== undefined) qs.set('days_ahead', String(params.days_ahead));
    const q = qs.toString();
    return request<ObligationOut[]>('GET', `/api/obligations${q ? `?${q}` : ''}`);
  },

  create: (body: {
    title: string;
    type?: string;
    jurisdiction?: string;
    frequency?: string;
    next_deadline?: string;
    owner?: string;
    regulation_id?: string;
    notes?: string;
    priority?: number;
  }) => request<ObligationOut>('POST', '/api/obligations', body),

  update: (id: string, body: Partial<ObligationOut>) =>
    request<ObligationOut>('PATCH', `/api/obligations/${id}`, body),

  complete: (id: string, completedBy: string) =>
    request<ObligationOut>('POST', `/api/obligations/${id}/complete`, { completed_by: completedBy }),

  snooze: (id: string, reason: string) =>
    request<ObligationOut>('POST', `/api/obligations/${id}/snooze`, { reason }),

  score: () => request<ComplianceScore>('GET', '/api/compliance/score'),

  status: (params?: { entity?: string; fund?: string }) => {
    const qs = new URLSearchParams();
    if (params?.entity) qs.set('entity', params.entity);
    if (params?.fund) qs.set('fund', params.fund);
    const q = qs.toString();
    return request<ComplianceStatus>('GET', `/api/compliance/status${q ? `?${q}` : ''}`);
  },
};

// ── KYC ─────────────────────────────────────────────────────────────────────

export const kycApi = {
  listClients: (params?: { status?: string; risk_rating?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.risk_rating) qs.set('risk_rating', params.risk_rating);
    const q = qs.toString();
    return request<KYCClientOut[]>('GET', `/api/kyc/clients${q ? `?${q}` : ''}`);
  },

  createClient: (body: {
    full_name: string;
    account_type?: string;
    fund_scheme?: string;
    nationality?: string;
    id_number?: string;
    date_of_birth?: string;
    place_of_birth?: string;
    address?: string;
    country_of_residence?: string;
    source_of_funds?: string;
    investment_amount?: number;
    purpose_of_investment?: string;
    rm_notes?: string;
    created_by?: string;
  }) => request<KYCClientOut>('POST', '/api/kyc/clients', body),

  updateClient: (id: string, body: Partial<KYCClientOut>) =>
    request<KYCClientOut>('PATCH', `/api/kyc/clients/${id}`, body),

  sanctionsCheck: (id: string) =>
    request<{ client_id: string; result: unknown }>('POST', `/api/kyc/clients/${id}/sanctions-check`),

  adverseMediaCheck: (id: string) =>
    request<{ client_id: string; result: unknown }>('POST', `/api/kyc/clients/${id}/adverse-media-check`),

  aiSummary: (id: string) =>
    request<{ client_id: string; result: unknown }>('POST', `/api/kyc/clients/${id}/ai-summary`),

  runAllChecks: (id: string) =>
    request<Record<string, unknown>>('POST', `/api/kyc/clients/${id}/run-all-checks`),

  approve: (id: string, reviewedBy: string) =>
    request<KYCClientOut>('POST', `/api/kyc/clients/${id}/approve`, { reviewed_by: reviewedBy }),

  rejectCase: (id: string, reviewedBy: string, reason?: string) =>
    request<KYCClientOut>('POST', `/api/kyc/clients/${id}/reject`, {
      reviewed_by: reviewedBy,
      rejection_reason: reason || null,
    }),

  zohoContacts: () =>
    request<{ configured: boolean; contacts: ZohoContact[]; message?: string }>(
      'GET', '/api/kyc/zoho-contacts'
    ),

  submitCase: (id: string) =>
    request<KYCClientOut>('POST', `/api/kyc/clients/${id}/submit`),
};

// ── Audit ────────────────────────────────────────────────────────────────────

export const auditApi = {
  list: (params?: { entity_type?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.entity_type) qs.set('entity_type', params.entity_type);
    if (params?.limit !== undefined) qs.set('limit', String(params.limit));
    const q = qs.toString();
    return request<AuditLogOut[]>('GET', `/api/audit${q ? `?${q}` : ''}`);
  },
};

// ── Documents ────────────────────────────────────────────────────────────────

export const documentsApi = {
  list: () => request<DocumentOut[]>('GET', '/api/documents'),
  get: (id: string) => request<DocumentOut>('GET', `/api/documents/${id}`),
  getContent: (id: string) =>
    request<{ document: DocumentOut; content: string }>('GET', `/api/documents/${id}/content`),
  create: (title: string, docType: string = 'policy') =>
    request<{ id: string; title: string; doc_type: string }>('POST', '/api/documents', { title, doc_type: docType }),
  saveContent: (id: string, title: string, docType: string, content: string) =>
    request<{ status: string; document_id: string; paragraph_count: number }>(
      'PUT', `/api/documents/${id}/content`, { title, doc_type: docType, content },
    ),
  export: async (id: string) => {
    const res = await fetch(`${API_BASE}/api/documents/${id}/export`, {
      method: 'POST',
      headers: { 'X-API-Key': API_KEY },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail ?? `HTTP ${res.status}`);
    }
    const blob = await res.blob();
    const disposition = res.headers.get('Content-Disposition') ?? '';
    const match = disposition.match(/filename="(.+)"/);
    const filename = match ? match[1] : `document_${id}.docx`;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
  delete: (id: string) => request<{ status: string; deleted: string }>('DELETE', `/api/documents/${id}`),
};

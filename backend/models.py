from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime, date


# ── Documents ──────────────────────────────────────────────────────────────

class DocumentOut(BaseModel):
    id: str
    title: str
    doc_type: Optional[str]
    description: Optional[str]
    version: int
    last_updated: Optional[str]
    updated_by: Optional[str]


class ParagraphOut(BaseModel):
    id: str
    doc_id: str
    order_index: float
    heading_level: int
    text: str
    is_deleted: int
    last_updated: Optional[str]
    updated_by: Optional[str]


# ── Regulations ────────────────────────────────────────────────────────────

class RegulationOut(BaseModel):
    id: str
    source: str
    doc_type: str
    tier: int
    title: str
    published_date: Optional[str]
    scraped_at: Optional[str]
    raw_url: Optional[str]
    content_hash: Optional[str]
    full_text: Optional[str]
    impact_level: Optional[str]
    impact_summary: Optional[str]
    affected_doc_id: Optional[str]
    affected_areas: Optional[str]
    confidence: Optional[float]
    slack_sent: int
    status: str


class DismissRequest(BaseModel):
    reason: str


# ── Diffs ──────────────────────────────────────────────────────────────────

class DiffOut(BaseModel):
    id: str
    regulation_id: str
    doc_id: Optional[str]
    paragraph_id: Optional[str]
    change_type: Optional[str]
    original_text: Optional[str]
    proposed_text: Optional[str]
    final_text: Optional[str]
    reason: Optional[str]
    confidence: Optional[float]
    status: str
    reviewed_by: Optional[str]
    reviewed_at: Optional[str]
    created_at: Optional[str]


class AcceptDiffRequest(BaseModel):
    reviewed_by: str


class AcceptEditedDiffRequest(BaseModel):
    reviewed_by: str
    final_text: str


class RejectDiffRequest(BaseModel):
    reviewed_by: str
    reason: str


class UndoDiffRequest(BaseModel):
    reviewed_by: str


# ── Obligations ────────────────────────────────────────────────────────────

class ObligationOut(BaseModel):
    id: str
    title: str
    type: Optional[str]
    jurisdiction: Optional[str]
    frequency: Optional[str]
    next_deadline: Optional[str]
    owner: Optional[str]
    status: str
    regulation_id: Optional[str]
    form_reference: Optional[str]
    notes: Optional[str]
    priority: int
    snoozed_reason: Optional[str]
    created_at: Optional[str]
    completed_at: Optional[str]


class ObligationCreate(BaseModel):
    title: str
    type: Optional[str] = None
    jurisdiction: Optional[str] = None
    frequency: Optional[str] = None
    next_deadline: Optional[str] = None
    owner: Optional[str] = None
    status: Optional[str] = "pending"
    regulation_id: Optional[str] = None
    form_reference: Optional[str] = None
    notes: Optional[str] = None
    priority: Optional[int] = 5


class ObligationUpdate(BaseModel):
    title: Optional[str] = None
    type: Optional[str] = None
    jurisdiction: Optional[str] = None
    frequency: Optional[str] = None
    next_deadline: Optional[str] = None
    owner: Optional[str] = None
    status: Optional[str] = None
    form_reference: Optional[str] = None
    notes: Optional[str] = None
    priority: Optional[int] = None


class CompleteObligationRequest(BaseModel):
    completed_by: str


class SnoozeObligationRequest(BaseModel):
    reason: str


class ComplianceScore(BaseModel):
    score: float
    breakdown: dict


# ── KYC ────────────────────────────────────────────────────────────────────

class KYCClientCreate(BaseModel):
    account_type: Optional[str] = None
    full_name: str
    fund_scheme: Optional[str] = None
    nationality: Optional[str] = None
    previous_nationality: Optional[str] = None
    id_number: Optional[str] = None
    date_of_birth: Optional[str] = None
    place_of_birth: Optional[str] = None
    address: Optional[str] = None
    country_of_residence: Optional[str] = None
    source_of_funds: Optional[str] = None
    investment_amount: Optional[float] = None
    purpose_of_investment: Optional[str] = None
    rm_notes: Optional[str] = None
    created_by: Optional[str] = None


class KYCClientUpdate(BaseModel):
    account_type: Optional[str] = None
    full_name: Optional[str] = None
    fund_scheme: Optional[str] = None
    nationality: Optional[str] = None
    previous_nationality: Optional[str] = None
    id_number: Optional[str] = None
    date_of_birth: Optional[str] = None
    place_of_birth: Optional[str] = None
    address: Optional[str] = None
    country_of_residence: Optional[str] = None
    source_of_funds: Optional[str] = None
    investment_amount: Optional[float] = None
    purpose_of_investment: Optional[str] = None
    rm_notes: Optional[str] = None
    risk_rating: Optional[str] = None


class KYCClientOut(BaseModel):
    id: str
    account_type: Optional[str]
    full_name: str
    fund_scheme: Optional[str]
    nationality: Optional[str]
    previous_nationality: Optional[str]
    id_number: Optional[str]
    date_of_birth: Optional[str]
    place_of_birth: Optional[str]
    address: Optional[str]
    country_of_residence: Optional[str]
    source_of_funds: Optional[str]
    investment_amount: Optional[float]
    purpose_of_investment: Optional[str]
    risk_rating: Optional[str]
    ai_risk_summary: Optional[str]
    sanctions_result: Optional[str]
    adverse_media_result: Optional[str]
    accredited_investor: int
    rm_notes: Optional[str]
    status: str
    rejection_reason: Optional[str]
    created_by: Optional[str]
    created_at: Optional[str]
    reviewed_by: Optional[str]
    reviewed_at: Optional[str]


class ApproveKYCRequest(BaseModel):
    reviewed_by: str


class RejectKYCRequest(BaseModel):
    reviewed_by: str
    rejection_reason: Optional[str] = None


# ── Slack ──────────────────────────────────────────────────────────────────

class SlackMessageOut(BaseModel):
    id: str
    thread_id: str
    channel_id: str
    user_slack_id: Optional[str]
    text: str
    direction: Optional[str]
    linked_entity_type: Optional[str]
    linked_entity_id: Optional[str]
    ts: Optional[str]
    created_at: Optional[str]


# ── Audit ──────────────────────────────────────────────────────────────────

class AuditLogOut(BaseModel):
    id: str
    ts: Optional[str]
    entity_type: Optional[str]
    entity_id: Optional[str]
    action: Optional[str]
    actor: Optional[str]
    reason: Optional[str]
    confidence: Optional[float]
    payload: Optional[str]


# ── Reports ────────────────────────────────────────────────────────────────

class MonthlyReportRequest(BaseModel):
    month: str  # YYYY-MM

/** 后端提供的有界自主行为记录，仅呈现可核对的身份与结果。 */
export interface TraceReceipt {
  guidance_id: string;
  sequence: number;
  run_id: string;
}
export interface TraceReference {
  kind: 'work_note' | 'world_environment' | 'world_event';
  source_id?: string;
  message_id?: string;
  journal_id?: string;
  record_id?: string;
  sequence?: number;
  abridged?: boolean;
  note_id?: string;
  revision?: number;
}
export interface AutonomyEntry {
  id: string;
  at: number;
  choice: 'attend_events' | 'forward' | 'observe' | 'review_work' | null;
  disposition: 'busy' | 'failed' | 'no_material' | 'observed' | 'paused' | 'pending' | 'submitted' | 'uncertain';
  references: TraceReference[];
  omitted: number;
  receipt?: TraceReceipt;
  admissions: (TraceReceipt & { shared: boolean })[];
  wakes: {
    call_id: string;
    due_at: number;
    receipt?: TraceReceipt;
    revision: number;
    run_id: string;
    status: string;
    wake_id: string;
  }[];
  actions: {
    call_id: string;
    memory?: { memory_id: string; revision: number | string };
    name: string;
    note?: { note_id: string; revision: number };
    outcome: string;
    run_id: string;
    turn_id: string;
  }[];
  truncated?: boolean;
}

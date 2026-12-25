import type {
  CtxClient as Client,
  ConnectionState,
  ConversationReceipt,
  ConversationSubmitRequest,
  JsonValue,
  StateRecord,
} from '@aurorabot/client';

export type PanelClient = Pick<Client, 'close' | 'subscribe'> & {
  configuration: Pick<Client['configuration'], 'get' | 'list' | 'save'>;
  conversation: Pick<Client['conversation'], 'cancel' | 'info' | 'query' | 'submit'>;
};
export interface Submission {
  order: number;
  error?: string;
  receipt?: ConversationReceipt;
  request: ConversationSubmitRequest;
  status:
    'accepted' | 'cancelled' | 'completed' | 'expired' | 'failed' | 'missing' | 'rejected' | 'sending' | 'uncertain';
}

export interface Activity {
  order: number;
  execution: string;
  instance: string;
  run: string;
  results: JsonValue[];
  session: string;
  text: string;
  reasoning?: string;
  tools: JsonValue[];
}

export interface RunGroup {
  key: string;
  order: number;
  id: string;
  session: string;
  messages: Submission[];
  activities: Activity[];
}

export interface PanelState {
  bot?: { bot_id: string; display_name: string };
  activities: Activity[];
  cancelling: boolean;
  connection: ConnectionState;
  instance: string;
  instances: string[];
  notice: string;
  ready: boolean;
  records: StateRecord[];
  session: string;
  submissions: Submission[];
  url: string;
}

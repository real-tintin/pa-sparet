import type { PublicView } from './types';

type Status = 'connecting' | 'open' | 'lost' | 'denied';

/** Follows the running game, and reconnects by itself when a phone has been asleep. */
export class LiveConnection<V extends PublicView> {
  /** undefined until the server has answered, null when there is nothing to show. */
  view = $state.raw<V | null | undefined>(undefined);
  status = $state<Status>('connecting');

  private socket: WebSocket | null = null;
  private clockOffset = 0;
  private failures = 0;
  private retry: ReturnType<typeof setTimeout> | undefined;
  private lastId = 0;
  // eslint-disable-next-line svelte/prefer-svelte-reactivity -- bookkeeping, never rendered
  private waiting = new Map<number, { resolve: () => void; reject: (error: Error) => void }>();
  private closed = false;

  constructor(
    private role: 'tv' | 'team' | 'host',
    private token?: string,
  ) {
    this.connect();
    document.addEventListener('visibilitychange', this.wake);
    window.addEventListener('online', this.wake);
  }

  /** The server's clock, in seconds, so countdowns agree on every screen. */
  now = () => Date.now() / 1000 + this.clockOffset;

  send(action: string, fields: Record<string, unknown> = {}): Promise<void> {
    if (this.socket?.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error('Ingen kontakt med spelservern. Försök igen strax.'));
    }
    const id = ++this.lastId;
    this.socket.send(JSON.stringify({ ...fields, id, action }));
    return new Promise((resolve, reject) => this.waiting.set(id, { resolve, reject }));
  }

  close() {
    this.closed = true;
    clearTimeout(this.retry);
    document.removeEventListener('visibilitychange', this.wake);
    window.removeEventListener('online', this.wake);
    this.socket?.close();
  }

  private connect() {
    clearTimeout(this.retry);
    const socket = new WebSocket(
      `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`,
    );
    this.socket = socket;
    socket.onopen = () => socket.send(JSON.stringify({ role: this.role, token: this.token }));
    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'state') {
        this.clockOffset = data.now - Date.now() / 1000;
        this.failures = 0;
        this.status = 'open';
        this.view = data.view;
      } else {
        const request = this.waiting.get(data.id);
        this.waiting.delete(data.id);
        if (data.error) request?.reject(new Error(data.error));
        else request?.resolve();
      }
    };
    socket.onclose = (event) => {
      if (this.socket !== socket) return;
      for (const { reject } of this.waiting.values()) {
        reject(new Error('Anslutningen bröts. Kontrollera om det gick fram.'));
      }
      this.waiting.clear();
      if (this.closed) return;
      if (event.code === 4401) {
        this.status = 'denied';
        return;
      }
      this.status = 'lost';
      this.retry = setTimeout(() => this.connect(), Math.min(300 * 2 ** this.failures++, 4000));
    };
  }

  private wake = () => {
    if (document.visibilityState === 'visible' && this.status === 'lost') {
      this.failures = 0;
      this.connect();
    }
  };
}

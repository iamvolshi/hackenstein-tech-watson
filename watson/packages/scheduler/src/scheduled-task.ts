export interface ScheduledTask {
  readonly id: string;
  readonly callback: () => void;
  readonly nextExecution: number;
  readonly interval: number;
  readonly cancelled: boolean;
}

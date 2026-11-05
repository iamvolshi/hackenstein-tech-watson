export interface SchedulerHandle {
  cancel(): void;
  isCancelled(): boolean;
}

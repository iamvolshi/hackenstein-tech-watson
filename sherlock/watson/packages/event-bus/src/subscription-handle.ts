export interface SubscriptionHandle {
  unsubscribe(): void;
  isActive(): boolean;
}

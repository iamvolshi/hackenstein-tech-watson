import { AllEventsFilter, TypeFilter, SourceFilter, type EventFilter } from '../src/index.js';
import { EventFactory, type EventType } from '@archetron/watson-events';

describe('EventFilter', () => {
  it('AllEventsFilter matches everything', () => {
    const factory = new EventFactory();
    const filter: EventFilter = new AllEventsFilter();
    const event = factory.createEvent('any.type' as EventType, {});

    expect(filter.matches(event)).toBe(true);
  });

  it('TypeFilter matches by type', () => {
    const factory = new EventFactory();
    const filter = new TypeFilter('runtime.started');

    const matching = factory.createEvent('runtime.started' as EventType, {});
    const nonMatching = factory.createEvent('runtime.stopped' as EventType, {});

    expect(filter.matches(matching)).toBe(true);
    expect(filter.matches(nonMatching)).toBe(false);
  });

  it('SourceFilter matches by source', () => {
    const factory = new EventFactory();
    const filter = new SourceFilter('my-service');

    const matching = factory.createEvent('some.event' as EventType, {}, { source: 'my-service' });
    const nonMatching = factory.createEvent('some.event' as EventType, {}, { source: 'other' });

    expect(filter.matches(matching)).toBe(true);
    expect(filter.matches(nonMatching)).toBe(false);
  });
});

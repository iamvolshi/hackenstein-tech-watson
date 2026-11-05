import {
  ConfigurationValidator,
  ConfigurationValidationError,
} from '../src/index.js';

describe('ConfigurationValidator', () => {
  describe('required', () => {
    it('passes for defined value', () => {
      expect(() =>
        ConfigurationValidator.required('hello', 'key'),
      ).not.toThrow();
    });

    it('throws for undefined', () => {
      expect(() =>
        ConfigurationValidator.required(undefined, 'myKey'),
      ).toThrow(ConfigurationValidationError);
    });

    it('throws for null', () => {
      expect(() =>
        ConfigurationValidator.required(null, 'myKey'),
      ).toThrow(ConfigurationValidationError);
    });
  });

  describe('string', () => {
    it('passes for strings', () => {
      expect(ConfigurationValidator.string('hello', 'key')).toBe('hello');
    });

    it('throws for non-strings', () => {
      expect(() => ConfigurationValidator.string(42, 'key')).toThrow(
        ConfigurationValidationError,
      );
    });
  });

  describe('number', () => {
    it('passes for numbers', () => {
      expect(ConfigurationValidator.number(42, 'key')).toBe(42);
    });

    it('passes for numeric strings', () => {
      expect(ConfigurationValidator.number('42', 'key')).toBe(42);
    });

    it('throws for NaN', () => {
      expect(() => ConfigurationValidator.number('not-a-number', 'key')).toThrow(
        ConfigurationValidationError,
      );
    });

    it('respects min range', () => {
      expect(() =>
        ConfigurationValidator.number(5, 'key', { min: 10 }),
      ).toThrow(ConfigurationValidationError);
    });

    it('respects max range', () => {
      expect(() =>
        ConfigurationValidator.number(15, 'key', { max: 10 }),
      ).toThrow(ConfigurationValidationError);
    });

    it('accepts value in range', () => {
      expect(ConfigurationValidator.number(7, 'key', { min: 1, max: 10 })).toBe(7);
    });
  });

  describe('boolean', () => {
    it('passes for booleans', () => {
      expect(ConfigurationValidator.boolean(true, 'key')).toBe(true);
      expect(ConfigurationValidator.boolean(false, 'key')).toBe(false);
    });

    it('throws for non-booleans', () => {
      expect(() => ConfigurationValidator.boolean('true', 'key')).toThrow(
        ConfigurationValidationError,
      );
    });
  });

  describe('enum', () => {
    it('passes for valid options', () => {
      expect(
        ConfigurationValidator.enum('dev', 'env', ['dev', 'prod']),
      ).toBe('dev');
    });

    it('throws for invalid options', () => {
      expect(() =>
        ConfigurationValidator.enum('staging', 'env', ['dev', 'prod']),
      ).toThrow(ConfigurationValidationError);
    });
  });

  describe('custom', () => {
    it('passes for valid predicate', () => {
      expect(() =>
        ConfigurationValidator.custom(5, 'key', (v) => (v as number) > 0),
      ).not.toThrow();
    });

    it('throws for invalid predicate', () => {
      expect(() =>
        ConfigurationValidator.custom(-1, 'key', (v) => (v as number) > 0),
      ).toThrow(ConfigurationValidationError);
    });

    it('uses custom error message', () => {
      expect(() =>
        ConfigurationValidator.custom(
          -1,
          'key',
          (v) => (v as number) > 0,
          'must be positive',
        ),
      ).toThrow('must be positive');
    });
  });

  describe('error messages', () => {
    it('includes property key', () => {
      try {
        ConfigurationValidator.string(42, 'myProp');
      } catch (err) {
        expect(err).toBeInstanceOf(ConfigurationValidationError);
        expect((err as ConfigurationValidationError).key).toBe('myProp');
      }
    });

    it('includes reason', () => {
      try {
        ConfigurationValidator.string(42, 'port');
      } catch (err) {
        expect((err as ConfigurationValidationError).reason).toContain(
          'expected string',
        );
      }
    });
  });
});

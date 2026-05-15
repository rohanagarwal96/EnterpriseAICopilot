import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AttributionTag, extractAttributions } from '../components/code-editor/AttributionTag';

describe('extractAttributions', (): void => {
  it('extracts a single file:line reference', (): void => {
    expect(extractAttributions('See src/paperless/consumer.py:42-89 for details'))
      .toEqual(['src/paperless/consumer.py:42-89']);
  });

  it('extracts multiple references', (): void => {
    expect(extractAttributions('models.py:10 and views.py:20-30'))
      .toEqual(['models.py:10', 'views.py:20-30']);
  });

  it('returns empty array when no references present', (): void => {
    expect(extractAttributions('no references here')).toEqual([]);
  });

  it('deduplicates repeated references', (): void => {
    expect(extractAttributions('See models.py:10 and also models.py:10 again'))
      .toEqual(['models.py:10']);
  });
});

describe('AttributionTag', (): void => {
  it('renders the source string', (): void => {
    render(<AttributionTag source="src/paperless/consumer.py:42" />);
    expect(screen.getByText('src/paperless/consumer.py:42')).toBeInTheDocument();
  });

  it('renders as a span', (): void => {
    const { container } = render(<AttributionTag source="foo.py:1" />);
    expect(container.querySelector('span')).toBeInTheDocument();
  });
});

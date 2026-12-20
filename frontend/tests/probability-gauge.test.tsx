import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ProbabilityGauge } from '../src/components/ProbabilityGauge'

describe('ProbabilityGauge', () => {
  it('shows the probability and the threshold in accessible text', () => {
    render(<ProbabilityGauge probability={0.7894} threshold={0.2} />)

    expect(screen.getByTestId('churn-probability')).toHaveTextContent('78.9%')
    expect(screen.getByText('Threshold 20.0%')).toBeInTheDocument()
    expect(
      screen.getByRole('img', {
        name: 'Churn probability 78.9 percent, decision threshold 20.0 percent',
      }),
    ).toBeInTheDocument()
  })

  it('clamps out-of-range values', () => {
    render(<ProbabilityGauge probability={1.4} threshold={-0.1} />)

    expect(screen.getByTestId('churn-probability')).toHaveTextContent('100.0%')
    expect(screen.getByText('Threshold 0.0%')).toBeInTheDocument()
  })
})

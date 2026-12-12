import { useLocation } from 'react-router-dom'

/** Shows the current router location so tests can assert on URL/search changes. */
export function LocationProbe() {
  const location = useLocation()
  return (
    <output data-testid="location">
      {location.pathname}
      {location.search}
    </output>
  )
}

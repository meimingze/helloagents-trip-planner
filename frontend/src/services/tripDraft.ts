import type { TripFormData } from '@/types'

let draft: TripFormData | undefined

export function setTripDraft(value: TripFormData) {
  draft = value
}

export function takeTripDraft() {
  const value = draft
  draft = undefined
  return value
}

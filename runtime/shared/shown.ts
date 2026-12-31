/** Whether an element is drawn at all. Safari has `checkVisibility` from 17.4. */
export const isShown = (element: Element): boolean => element.checkVisibility?.() ?? element.getClientRects().length > 0

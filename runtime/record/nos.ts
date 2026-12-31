// The letter of the nth step beside a decision: a to z, then aa, ab. A step is "3b" on the map (runtime/map/shape.ts) and in
// what is said of a flow's problems (flows.ts).
export const letter = (n: number): string => (n < 26 ? '' : letter(Math.floor(n / 26) - 1)) + String.fromCharCode(97 + (n % 26))

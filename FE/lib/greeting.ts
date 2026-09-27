export type Greeting = "Good morning" | "Good afternoon" | "Good evening" | "Good night";

export function getGreetingForHour(hour: number): Greeting {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23) {
    throw new RangeError("hour must be an integer between 0 and 23");
  }

  if (hour < 5 || hour >= 23) return "Good night";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

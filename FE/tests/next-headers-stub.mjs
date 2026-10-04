// Stands in for next/headers when tests load server modules outside a request.
export async function headers() {
  return new Headers();
}

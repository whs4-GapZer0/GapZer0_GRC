/** `application/problem+json` error body, thrown by every evidence data function. */
export class ApiProblem extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
    this.name = "ApiProblem";
  }
}

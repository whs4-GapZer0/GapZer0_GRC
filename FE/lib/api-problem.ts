/** `application/problem+json` error body, thrown by every evidence data function. */
export class ApiProblem extends Error {
  /** `details` carries an operation's structured reasons, e.g. closeIssue's `{ blockers }`. */
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message);
    this.name = "ApiProblem";
  }
}

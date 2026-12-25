import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, extractErrorMessage, fetchSamples, runQuery } from "./client";

describe("API client error mapping", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("extracts the API message field and ignores raw HTML/text", () => {
    expect(extractErrorMessage({ message: "Quota exhausted" }, 429)).toBe("Quota exhausted");
    expect(extractErrorMessage({ detail: "File exceeds limit" }, 413)).toBe("File exceeds limit");
    expect(extractErrorMessage("<html><body>502 Bad Gateway</body></html>", 502)).toBe(
      "Request failed (HTTP 502)."
    );
  });

  it("throws ApiError with only the message field on 502 JSON error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        json: async () => ({ status: "error", message: "The AI service took too long." }),
      })
    );

    await expect(runQuery("sid-1", "count buses", [])).rejects.toMatchObject({
      name: "ApiError",
      status: 502,
      message: "The AI service took too long.",
    });
  });

  it("never leaks raw server text when error response is non-JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        json: async () => {
          throw new SyntaxError("Unexpected token <");
        },
        text: async () => "<html>Internal Trace</html>",
      })
    );

    try {
      await fetchSamples();
      expect.unreachable("should have thrown");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).message).toBe("Request failed (HTTP 500).");
      expect((err as ApiError).message).not.toContain("Internal Trace");
    }
  });
});

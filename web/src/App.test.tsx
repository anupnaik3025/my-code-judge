import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";

import { App } from "./App";

const mockHealth = {
  status: "ok",
  service: "My Code Judge",
  environment: "test",
  execution_backend: "local",
  rate_limit_per_minute: 15,
  problem_count: 1,
};

const mockProblems = [
  {
    id: 1,
    slug: "two-sum",
    title: "Two Sum",
    difficulty: "Easy",
    category: "Arrays & Hashing",
    acceptance_rate: 80.0,
    submission_count: 5,
    solved_by_me: false,
  },
];

const mockDetail = {
  ...mockProblems[0],
  statement: "Find two indices adding up to target.",
  constraints: "2 <= n <= 10^4",
  examples: [{ input: "4\n2 7 11 15\n9", output: "0 1", explanation: "2 + 7 = 9" }],
  starter_code: {
    python: "print('0 1')",
    javascript: "console.log('0 1')",
    java: "class Main {}",
  },
  time_limit_ms: 2000,
  memory_limit_mb: 128,
};

describe("My Code Judge App", () => {
  it("renders problem list, problem detail, and sandbox status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) {
          return new Response(JSON.stringify(mockHealth), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (url.includes("/problems/two-sum")) {
          return new Response(JSON.stringify(mockDetail), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (url.includes("/problems")) {
          return new Response(JSON.stringify(mockProblems), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        return new Response("[]", { status: 200, headers: { "content-type": "application/json" } });
      })
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("My Code Judge")).toBeInTheDocument();
      expect(screen.getByText(/Local Sandbox/i)).toBeInTheDocument();
      expect(screen.getAllByText("Two Sum").length).toBeGreaterThanOrEqual(1);
    });
  });
});

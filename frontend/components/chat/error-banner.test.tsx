import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ErrorBanner } from "@/components/chat/error-banner";
import type { ErrorEvent } from "@/lib/events";

const error = (overrides: Partial<ErrorEvent> = {}): ErrorEvent => ({
  type: "error",
  code: "provider_error",
  message: "The model provider is having trouble.",
  retryable: true,
  ...overrides,
});

describe("ErrorBanner", () => {
  it("announces the message as an alert", () => {
    render(<ErrorBanner error={error()} />);
    expect(screen.getByRole("alert").textContent).toContain("The model provider is having trouble.");
  });

  it("offers Try again only when retrying can help", () => {
    const onRetry = vi.fn();
    const { rerender } = render(<ErrorBanner error={error({ retryable: false })} onRetry={onRetry} />);
    expect(screen.queryByRole("button", { name: /try again/i })).toBeNull();

    rerender(<ErrorBanner error={error()} onRetry={onRetry} />);
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("adds a hint for errors the user can fix", () => {
    render(<ErrorBanner error={error({ code: "billing", retryable: false })} />);
    expect(screen.getByText(/pick another model/i)).toBeTruthy();
  });
});

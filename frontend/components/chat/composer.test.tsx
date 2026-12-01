import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Composer } from "@/components/chat/composer";

function setup(props: Partial<Parameters<typeof Composer>[0]> = {}) {
  const onSend = vi.fn();
  render(<Composer isStreaming={false} disabled={false} onSend={onSend} onStop={vi.fn()} {...props} />);
  return { onSend, box: screen.getByRole("textbox"), send: screen.queryByRole("button", { name: "Send message" }) };
}

describe("Composer", () => {
  it("keeps Send disabled until there is something to send", () => {
    const { box, send } = setup();
    expect((send as HTMLButtonElement | null)?.disabled).toBe(true);
    fireEvent.change(box, { target: { value: "   " } });
    expect((send as HTMLButtonElement | null)?.disabled).toBe(true);
    fireEvent.change(box, { target: { value: "How many vacation days?" } });
    expect((send as HTMLButtonElement | null)?.disabled).toBe(false);
  });

  it("sends the trimmed text on Enter and clears the box", () => {
    const { box, onSend } = setup();
    fireEvent.change(box, { target: { value: "  How many vacation days?  " } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("How many vacation days?", [], false);
    expect((box as HTMLTextAreaElement).value).toBe("");
  });

  it("starts a new line on Shift+Enter instead of sending", () => {
    const { box, onSend } = setup();
    fireEvent.change(box, { target: { value: "First line" } });
    fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("swaps Send for Stop while an answer is streaming, and Enter does nothing", () => {
    const { box, onSend, send } = setup({ isStreaming: true });
    expect(send).toBeNull();
    expect(screen.getByRole("button", { name: "Stop generating" })).toBeTruthy();
    fireEvent.change(box, { target: { value: "Another question" } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(onSend).not.toHaveBeenCalled();
  });
});

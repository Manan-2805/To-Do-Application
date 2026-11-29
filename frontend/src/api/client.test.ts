import { afterEach, expect, it, vi } from "vitest";

import { client } from "./client";

const success = () => Response.json({ success: true, data: "ok" });
const unauthorized = () =>
  Response.json({ success: false, error: { message: "Expired" } }, { status: 401 });

afterEach(() => vi.unstubAllGlobals());

it("shares one refresh among concurrent requests and retries each once", async () => {
  let rotated = false;
  const refresh = vi.fn(async () => {
    await Promise.resolve();
    rotated = true;
    return success();
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url.endsWith("/refresh") ? refresh() : rotated ? success() : unauthorized()
    )
  );
  expect(await Promise.all([client.get("/tasks/"), client.get("/audit/")])).toEqual(["ok", "ok"]);
  expect(refresh).toHaveBeenCalledTimes(1);
});

it("reports a terminal session once without retrying indefinitely", async () => {
  const expired = vi.fn();
  window.addEventListener("todosphere:session-expired", expired, { once: true });
  const fetch = vi.fn(async () => unauthorized());
  vi.stubGlobal("fetch", fetch);
  await expect(client.get("/tasks/")).rejects.toThrow("Expired");
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(expired).toHaveBeenCalledTimes(1);
});

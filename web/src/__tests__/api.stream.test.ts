import { afterEach, describe, expect, it, vi } from 'vitest'
import { StreamError, streamReview } from '../api'

function sse(frames: string[]): Response {
  const enc = new TextEncoder()
  const body = new ReadableStream<Uint8Array>({
    start(c) {
      for (const f of frames) c.enqueue(enc.encode(f))
      c.close()
    },
  })
  return new Response(body, { status: 200, headers: { 'content-type': 'text/event-stream' } })
}

afterEach(() => vi.unstubAllGlobals())

describe('streamReview', () => {
  it('reports a stream that ends without complete or error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => sse(['event: stage\ndata: {"stage":"defects"}\n\n'])))
    const onError = vi.fn()
    const onComplete = vi.fn()
    await expect(streamReview({} as never, { onError, onComplete })).rejects.toBeInstanceOf(StreamError)
    expect(onComplete).not.toHaveBeenCalled()
    expect((onError.mock.calls[0][0] as StreamError).reason).toBe('stream_incomplete')
  })

  it('resolves after a complete event', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => sse(['event: complete\ndata: {"run_id":"r1"}\n\n'])))
    const onError = vi.fn()
    const onComplete = vi.fn()
    await streamReview({} as never, { onError, onComplete })
    expect(onComplete).toHaveBeenCalledOnce()
    expect(onError).not.toHaveBeenCalled()
  })
})

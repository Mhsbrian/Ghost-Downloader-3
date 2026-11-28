# Browser Service does not use websockets.serve

Browser Service and the Aria2 RPC Server both sit on the Loopback Server, which tracks and
closes all connections in one place. WebSocket is implemented by a shared WebSocketStream
(the Sans-I/O `ServerProtocol` from websockets plus asyncio streams). Aria2 has to serve both
HTTP POST and WebSocket on the same port, and `websockets.serve` cannot handle a POST with a
body, so Aria2 needed Sans-I/O anyway. Having Browser Service use it too means there is one
implementation each of connection lifecycle and RFC 6455 behaviour.

## Considered Options

- **Make `open(sockets) -> Listening` the Loopback Server seam and keep `websockets.serve`
  for Browser**: every adapter would have to implement "take all connections down on close"
  itself, which is exactly where the defect was: under uvloop, WebSocket connections stayed
  alive after Aria2 stopped.

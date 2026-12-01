{{imports}}
using Centrifugal.Cent;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

// Names the fragments take from earlier blocks or from the app.
await using var client = new CentClient(new CentClientOptions { ApiEndpoint = "http://localhost:8000/api" });
var ct = CancellationToken.None;
object order = new { id = 42, status = "paid" };
object data = new { text = "hi" };
string[] channels = ["news:1", "news:2"];
var key = "notice-7";
ILogger logger = NullLogger.Instance;

{{code}}

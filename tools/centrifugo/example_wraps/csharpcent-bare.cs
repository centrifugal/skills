{{imports}}
using Centrifugal.Cent;

// Names the fragments take from the app.
var apiKey = Environment.GetEnvironmentVariable("CENTRIFUGO_API_KEY");
var secret = "secret";
var end = DateTimeOffset.UtcNow.AddHours(1);

{{code}}

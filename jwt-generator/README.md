# Local JWT generator

Requires Go 1.25.4 or later. Create an ignored `.env` in this folder with
`JWT_SECRET` set to the same 36-byte development secret as your local verifier.
Use a disposable secret for standalone testing.

From the repository root in Bash, run

```bash
bash jwt-generator/run.sh -h
bash jwt-generator/run.sh
bash jwt-generator/run.sh -username alice -role 'Client User' -ttl 30m
```

The default token is for `mock-customer` with the `Client User` role and a
100-minute lifetime. The command prints a Bearer token. Keep it out of logs.

You can also run `go run .` with the same flags inside this folder.

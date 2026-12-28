# Development stack

Run from this folder with Bash and Docker Compose v2. Use `bash run.sh config` to validate, `bash run.sh upd` to start, `bash run.sh shell` for the Go builder and `bash run.sh stop` to stop. The same Make targets remain available.

Linux, WSL and macOS without Colima bind CoreDNS to 127.0.0.1 by default. Override with COLIMA_IP. Ensure port 53 is free. On macOS with Colima installed, upd uses sudo to configure /etc/resolver/localstack.dev and flush DNS caches. Stop preserves the resolver file.

## Optional macOS prerequisites

```
# Install awscli and awslocal
brew install awscli
pipx install awscli-local

# Colima start with network address enabled
colima start --network-address
```

### Sample usages

```
awslocal s3 mb s3://my-test-bucket && awslocal s3 ls
```

FROM golang:1.22-alpine

ARG TARGETARCH
ARG PROTOC_VERSION=25.3
ARG BUF_VERSION=1.32.2

RUN apk add --no-cache \
    git \
    make \
    bash \
    curl \
    unzip

# Install protoc
RUN case "$TARGETARCH" in amd64) arch=x86_64 ;; arm64) arch=aarch_64 ;; *) exit 1 ;; esac && \
    curl -fLO https://github.com/protocolbuffers/protobuf/releases/download/v${PROTOC_VERSION}/protoc-${PROTOC_VERSION}-linux-${arch}.zip && \
    unzip protoc-${PROTOC_VERSION}-linux-${arch}.zip -d /usr/local && \
    rm protoc-${PROTOC_VERSION}-linux-${arch}.zip

# Install Go protobuf plugins (pinned versions)
RUN go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.33.0 && \
    go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@v1.3.0

# Install Buf v2
RUN case "$TARGETARCH" in amd64) arch=x86_64 ;; arm64) arch=aarch64 ;; *) exit 1 ;; esac && \
    curl -fsSL \
    https://github.com/bufbuild/buf/releases/download/v${BUF_VERSION}/buf-Linux-${arch} \
    -o /usr/local/bin/buf && \
    chmod +x /usr/local/bin/buf

ENV PATH="/go/bin:/usr/local/bin:$PATH"

WORKDIR /workspace

CMD ["bash"]

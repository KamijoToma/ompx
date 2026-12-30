FROM node:22-bookworm@sha256:9e8b1147e80ab337b0f2f41bfac690fea276ca07260da6131096cee403152d63
RUN npm install --prefix /opt/agent --ignore-scripts --no-fund --no-audit \
      @oven/bun-linux-x64@1.5.0 @oh-my-pi/pi-coding-agent@19.8.16 \
      @oh-my-pi/pi-natives-linux-x64@19.8.16 typescript-language-server typescript \
 && ln -s /opt/agent/node_modules/@oven/bun-linux-x64/bin/bun /usr/local/bin/bun \
 && ln -s /usr/local/bin/bun /usr/local/bin/bunx
ENV PATH=/opt/agent/node_modules/.bin:$PATH HOME=/tmp/home PI_AUTO_QA=0 NO_COLOR=1 CI=true
RUN omp --version && git --version && bun --version
WORKDIR /work

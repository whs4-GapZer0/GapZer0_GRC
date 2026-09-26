import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Emit only the server runtime and its production dependencies for EC2.
  // The Docker runtime stage copies this output instead of the build-stage
  // node_modules directory, which also contains development tooling.
  output: "standalone",
};

export default nextConfig;

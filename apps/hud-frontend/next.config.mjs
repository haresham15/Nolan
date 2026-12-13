import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "export",
  experimental: {
    externalDir: true,
  },
  webpack: (config) => {
    config.resolve.alias["@nolan/orb-core"] = path.resolve(
      __dirname,
      "../../packages/nolan-orb/src/index.ts"
    );
    return config;
  },
};

export default nextConfig;

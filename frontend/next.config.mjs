// The built page is plain files, served by the Python app under /static. Nobody needs Node to run ReqBreak.
const dev = process.env.NODE_ENV === "development";
export default {
  output: dev ? undefined : "export",
  assetPrefix: dev ? undefined : "/static",
  typescript: { ignoreBuildErrors: true },
  // While developing, the Python app on port 8517 answers the calculations.
  ...(dev && { rewrites: async () => ["/api/:path*", "/samples/:path*"].map(source => ({ source, destination: `http://localhost:8517${source}` })) }),
};

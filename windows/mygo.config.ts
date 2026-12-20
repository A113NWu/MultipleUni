import { defineConfig } from "mygo-cli";

export default defineConfig({
  name: "MultipleUni",
  slug: "multipleuni",
  identifier: "com.multipleuni.desktop",
  version: "1.0.0",
  icon: "assets/icon.png",
  // The window loads the live MultipleUni portal; the embedded frontend is
  // only the offline/retry page and the server address dialog.
  frontendDist: "web",
  bindings: "src/mygo.ts",
  out: "build",
});

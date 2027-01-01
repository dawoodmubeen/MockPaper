import { Client } from "https://esm.sh/appwrite@17.0.0";

const client = new Client()
  .setEndpoint("https://sgp.cloud.appwrite.io/v1")
  .setProject("6b37c396003b4f74eb98");

client.ping().catch(() => {});

export { client };

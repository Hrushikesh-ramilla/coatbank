import com.amazonaws.services.dynamodbv2.local.main.ServerRunner;
import org.eclipse.jetty.server.Server;
import org.eclipse.jetty.server.ServerConnector;

/** Start the pinned DynamoDB Local JAR on loopback only. */
class CoatBankLocal {
    public static void main(String[] args) throws Exception {
        var database = ServerRunner.createServerFromCommandLineArgs(args);
        // This JAR has a port flag but no bind-address flag. Configure Jetty
        // before start. An incompatible JAR must fail instead of binding publicly.
        var field = database.getClass().getDeclaredField("server");
        field.setAccessible(true);
        var server = (Server) field.get(database);
        var connectors = server.getConnectors();
        if (connectors.length == 0) throw new IllegalStateException("No connector");
        for (var connector : connectors) {
            ((ServerConnector) connector).setHost("127.0.0.1");
        }
        database.start();
        database.join();
    }
}

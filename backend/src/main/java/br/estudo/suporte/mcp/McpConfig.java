package br.estudo.suporte.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpConfig {

    /** O starter do servidor MCP publica todas as tools deste provider. */
    @Bean
    ToolCallbackProvider registroToolsProvider(RegistroTools tools) {
        return MethodToolCallbackProvider.builder().toolObjects(tools).build();
    }
}

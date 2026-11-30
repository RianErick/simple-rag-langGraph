package br.estudo.suporte.chat;

import java.time.Duration;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** Cliente HTTP do agente Python. Síncrono para manter o exemplo mínimo (ver README: versão assíncrona com Kafka). */
@Component
public class AgenteClient {

    private final RestClient http;

    public AgenteClient(@Value("${suporte.agente-url}") String url,
                        @Value("${suporte.service-token}") String serviceToken) {
        var fabrica = new SimpleClientHttpRequestFactory();
        fabrica.setConnectTimeout(Duration.ofSeconds(3));
        fabrica.setReadTimeout(Duration.ofSeconds(90));   // agente pode fazer várias chamadas à LLM
        this.http = RestClient.builder()
                .baseUrl(url)
                .requestFactory(fabrica)
                .defaultHeader("X-Service-Token", serviceToken)
                .build();
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> conversar(String threadId, long usuarioId, String mensagem) {
        return http.post().uri("/chat")
                .body(Map.of("thread_id", threadId, "usuario_id", usuarioId, "mensagem", mensagem))
                .retrieve().body(Map.class);
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> retomar(String threadId, long usuarioId, boolean aprovado) {
        return http.post().uri("/retomar")
                .body(Map.of("thread_id", threadId, "usuario_id", usuarioId, "aprovado", aprovado))
                .retrieve().body(Map.class);
    }
}

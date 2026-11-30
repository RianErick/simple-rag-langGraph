package br.estudo.suporte;

import br.estudo.suporte.usuario.Usuario;
import br.estudo.suporte.usuario.UsuarioRepository;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Duas fronteiras de confiança:
 *  - /api/**  : usuário final, token Bearer  (DEMO; em produção: JWT validado com o IdP)
 *  - /mcp/**  : só o agente, com token de serviço (em produção: mTLS ou OAuth client credentials)
 */
@Component
public class Autenticacao extends OncePerRequestFilter {

    public static final String USUARIO = "usuario";

    private final UsuarioRepository usuarios;
    private final byte[] serviceToken;

    public Autenticacao(UsuarioRepository usuarios, @Value("${suporte.service-token}") String serviceToken) {
        this.usuarios = usuarios;
        this.serviceToken = serviceToken.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        String path = req.getRequestURI();

        if (path.startsWith("/mcp")) {
            String token = Optional.ofNullable(req.getHeader("X-Service-Token")).orElse("");
            // comparação em tempo constante (evita timing attack)
            if (!MessageDigest.isEqual(serviceToken, token.getBytes(StandardCharsets.UTF_8))) {
                res.sendError(401, "token de serviço inválido");
                return;
            }
        } else if (path.startsWith("/api/")) {
            String auth = Optional.ofNullable(req.getHeader("Authorization")).orElse("");
            Optional<Usuario> usuario = auth.startsWith("Bearer ")
                    ? usuarios.porToken(auth.substring(7)) : Optional.empty();
            if (usuario.isEmpty()) {
                res.sendError(401, "não autenticado");
                return;
            }
            req.setAttribute(USUARIO, usuario.get());
        }
        chain.doFilter(req, res);
    }
}

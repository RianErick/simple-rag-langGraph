package br.estudo.suporte.chat;

import java.util.regex.Pattern;

/**
 * LGPD — minimização: dados pessoais são mascarados ANTES de sair do backend,
 * ou seja, não chegam ao provedor de LLM, ao trace nem aos logs do agente.
 * Regex cobre o básico; em produção, combinar com um detector de NER (ex.: Presidio, Azure AI Language PII).
 */
public final class MascaraPii {

    private static final Pattern CPF = Pattern.compile("\\b\\d{3}\\.?\\d{3}\\.?\\d{3}-?\\d{2}\\b");
    private static final Pattern EMAIL = Pattern.compile("[\\w.+-]+@[\\w-]+\\.[\\w.]+");
    private static final Pattern CARTAO = Pattern.compile("\\b(?:\\d[ -]?){13,16}\\b");
    private static final Pattern TELEFONE = Pattern.compile("\\(?\\b\\d{2}\\)?\\s?9?\\d{4}-?\\d{4}\\b");

    private MascaraPii() {}

    public static String mascarar(String texto) {
        if (texto == null) return null;
        String t = CPF.matcher(texto).replaceAll("[CPF]");
        t = EMAIL.matcher(t).replaceAll("[EMAIL]");
        t = CARTAO.matcher(t).replaceAll("[CARTAO]");
        t = TELEFONE.matcher(t).replaceAll("[TELEFONE]");
        return t;
    }
}

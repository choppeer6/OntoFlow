package com.example.demo.quality;

public final class PayOrderQualityProfile {

    public static final String TARGET = "PayOrder";
    public static final String TIMEOUT = "3s";
    public static final int RETRY = 3;
    public static final boolean IDEMPOTENT = true;
    public static final boolean AUDIT = true;

    private PayOrderQualityProfile() {
    }

    public static String describePayOrder() {
        return "timeout=" + TIMEOUT + ", retry=" + RETRY + ", idempotent=" + IDEMPOTENT + ", audit=" + AUDIT;
    }
}

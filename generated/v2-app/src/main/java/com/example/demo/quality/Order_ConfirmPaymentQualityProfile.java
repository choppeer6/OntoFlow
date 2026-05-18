package com.example.demo.quality;

public final class Order_ConfirmPaymentQualityProfile {

    public static final String TARGET = "Order_ConfirmPayment";
    public static final String TIMEOUT = "3000ms";
    public static final int RETRY = 3;
    public static final boolean IDEMPOTENT = false;
    public static final boolean AUDIT = true;

    private Order_ConfirmPaymentQualityProfile() {
    }

    public static String describeOrder_ConfirmPayment() {
        return "timeout=" + TIMEOUT + ", retry=" + RETRY + ", idempotent=" + IDEMPOTENT + ", audit=" + AUDIT;
    }
}

package com.example.demo.compensation;

import org.springframework.stereotype.Component;

@Component
public class PayOrderCompensation {

    /**
     * On Failure
     * RefundPayment
     * RestoreOrderState
     */
    public void compensatePayOrder() {
        // TODO: execute compensation steps
        // compensation action: RefundPayment
        // compensation action: RestoreOrderState
    }
}

package com.example.demo.compensation;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class PayOrderCompensation {

    private static final Logger log = LoggerFactory.getLogger(PayOrderCompensation.class);

    /**
     * On Failure
     * RefundPayment
     * RestoreOrderState
     */
    public void compensatePayOrder() {
        log.info("Starting PayOrder compensation: RefundPayment and RestoreOrderState");
        // compensation action: RefundPayment
        log.info("Refunding payment...");
        // compensation action: RestoreOrderState
        log.info("Restoring order state to DRAFT...");
        log.info("PayOrder compensation completed.");
    }
}

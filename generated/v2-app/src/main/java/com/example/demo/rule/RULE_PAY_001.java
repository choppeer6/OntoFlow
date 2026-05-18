package com.example.demo.rule;

import com.example.demo.domain.Order;
import org.springframework.stereotype.Component;

@Component
public class RULE_PAY_001 {

    /**
     * Expression
     * ABS(paymentAmount - orderAmount) <= 0.01

     */
    public Boolean evaluate(Order input) {
        if (input == null) {
            throw new IllegalArgumentException("input must not be null");
        }

        return ABS(paymentAmount - orderAmount) <= 0.01;
    }
}

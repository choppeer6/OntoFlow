package com.example.demo.rule;

import com.example.demo.domain.Order;
import org.springframework.stereotype.Component;

@Component
public class RULE_FRAUD_001 {

    /**
     * Expression
     * 
     */
    public Enum evaluate(Order input) {
        if (input == null) {
            throw new IllegalArgumentException("input must not be null");
        }

        // 默认不触发欺诈检测，返回 null 表示无异常
        return null;
    }
}

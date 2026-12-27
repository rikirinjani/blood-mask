USE `synthetic`;
CREATE TABLE `people` (`id` int NOT NULL, `born` date DEFAULT NULL, `hired` date NOT NULL, `phone` bigint DEFAULT NULL, `score` decimal(6,2) NOT NULL, `at` datetime NOT NULL, `yr` year DEFAULT NULL, `flag` tinyint(1) NOT NULL, PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `people` VALUES (1,NULL,'2000-01-01',NULL,0.00,'2000-01-01 00:00:00',2000,0),(2,NULL,'2000-01-01',NULL,0.00,'2000-01-01 00:00:00',NULL,0);

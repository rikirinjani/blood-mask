USE `synthetic`;
CREATE TABLE `people` (`id` int NOT NULL, `born` date DEFAULT NULL, `hired` date NOT NULL, `phone` bigint DEFAULT NULL, `score` decimal(6,2) NOT NULL, `at` datetime NOT NULL, `yr` year DEFAULT NULL, `flag` tinyint(1) NOT NULL, PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `people` VALUES (1,'1990-05-17','2015-03-01',5550101234,87.50,'2020-01-02 03:04:05',1999,1),(2,NULL,'2016-06-15',NULL,0.00,'2021-12-31 23:59:59',NULL,0);
